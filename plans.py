"""Plan lifecycle. The approval gate lives here: a plan is followable ONLY when status == approved."""
from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Exercise, MemberProfile, PlanTemplate, User, WorkoutPlan, utcnow
from ..safety import DISCLAIMER, output_is_safe, scan_text
from . import llm
from .planner import PlanDraft, PlannedItem, choose_template, build_plan_from_template, fallback_plan, training_days

RESTRICTED_MESSAGE = (
    "Your profile lists an injury, pain, pregnancy-related concern or medical restriction. FitGuide cannot generate "
    "exercises for this. Please speak with a qualified healthcare professional and your gym trainer first."
)


def library_for_gym(db: Session, gym_id: int) -> list[Exercise]:
    return list(db.scalars(select(Exercise).where(Exercise.gym_id == gym_id, Exercise.is_approved.is_(True))))


def templates_for_gym(db: Session, gym_id: int) -> list[PlanTemplate]:
    return list(db.scalars(select(PlanTemplate).where(PlanTemplate.gym_id == gym_id, PlanTemplate.is_approved.is_(True))))


def generate_plan(db: Session, member: User, profile: MemberProfile, requested_by: User) -> WorkoutPlan:
    """Create a PENDING plan for the trainer to review. Restricted profiles get no plan at all."""
    if scan_text(profile.limitations).flagged:
        raise HTTPException(422, RESTRICTED_MESSAGE)

    library = library_for_gym(db, member.gym_id)
    exercises = {ex.slug: ex for ex in library}
    templates = templates_for_gym(db, member.gym_id)

    draft: PlanDraft | None = None
    if llm.llm_enabled():
        allowed = {ex.slug for ex in library}
        payload = {
            "member": {
                "experience_level": profile.experience_level,
                "fitness_goal": profile.fitness_goal,
                "available_days": training_days(profile),
                "workout_minutes": profile.workout_minutes,
                "equipment": profile.equipment,
            },
            "library": [
                {"slug": ex.slug, "name": ex.name, "muscle_group": ex.muscle_group, "equipment": ex.equipment, "level": ex.level}
                for ex in library
                if ex.equipment in set(profile.equipment or []) | {"bodyweight"}
            ],
        }
        out = llm.generate_plan(payload, allowed)
        if out and output_is_safe(out.summary + " " + out.title):
            items = [
                PlannedItem(
                    day=item.day,
                    exercise_slug=item.exercise_slug,
                    # The LLM may only add a prescription when the library itself has one.
                    sets=item.sets if exercises[item.exercise_slug].default_sets is not None else None,
                    reps=item.reps if exercises[item.exercise_slug].default_reps is not None else None,
                    rest_seconds=item.rest_seconds if exercises[item.exercise_slug].default_rest_seconds is not None else None,
                )
                for item in out.items
                if item.day <= training_days(profile)
            ]
            if items:
                draft = PlanDraft(title=out.title, summary=out.summary, source="ai", items=items)

    if draft is None:
        draft = fallback_plan(profile, templates, exercises)
    if draft is None:
        raise HTTPException(422, "No approved template fits this member's level and equipment yet. Ask your trainer to add one.")

    previous = db.scalars(
        select(WorkoutPlan).where(WorkoutPlan.member_id == member.id, WorkoutPlan.status.in_(["pending", "approved"]))
    ).all()
    for old in previous:
        old.status = "superseded"

    plan = WorkoutPlan(
        gym_id=member.gym_id,
        member_id=member.id,
        created_by_id=requested_by.id,
        source=draft.source,
        status="pending",
        title=draft.title,
        summary=draft.summary,
        items=[item.as_dict() for item in draft.items],
        revision=(max((p.revision for p in previous), default=0) + 1),
        supersedes_id=previous[0].id if previous else None,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def approve(db: Session, plan: WorkoutPlan, trainer: User, note: str = "") -> WorkoutPlan:
    if plan.status != "pending":
        raise HTTPException(409, "Only a plan waiting for approval can be approved")
    plan.status = "approved"
    plan.trainer_note = note
    plan.reviewed_by_id = trainer.id
    plan.reviewed_at = utcnow()
    db.commit()
    return plan


def reject(db: Session, plan: WorkoutPlan, trainer: User, note: str = "") -> WorkoutPlan:
    if plan.status != "pending":
        raise HTTPException(409, "Only a plan waiting for approval can be rejected")
    plan.status = "rejected"
    plan.trainer_note = note
    plan.reviewed_by_id = trainer.id
    plan.reviewed_at = utcnow()
    db.commit()
    return plan


def edit(db: Session, plan: WorkoutPlan, trainer: User, items: list[dict], title: str | None, note: str) -> WorkoutPlan:
    """A trainer edit keeps the plan pending: the edited version must be approved before the member sees it."""
    if plan.status not in ("pending", "approved"):
        raise HTTPException(409, "This plan can no longer be edited")
    library = {ex.slug: ex for ex in library_for_gym(db, plan.gym_id)}
    clean: list[dict] = []
    for raw in items:
        slug = raw.get("exercise_slug")
        if slug not in library:
            raise HTTPException(422, f"Exercise '{slug}' is not in the gym's approved library")
        # The trainer is the approver, so a prescription they type is kept. AI output never gets one (see generate_plan).
        clean.append(
            {
                "day": int(raw["day"]),
                "exercise_slug": slug,
                "sets": raw.get("sets"),
                "reps": raw.get("reps"),
                "rest_seconds": raw.get("rest_seconds"),
            }
        )
    plan.items = clean
    if title:
        plan.title = title
    plan.status = "pending"
    plan.reviewed_by_id = trainer.id
    plan.trainer_note = note
    plan.reviewed_at = utcnow()
    db.commit()
    return plan


def followable_plan(db: Session, member: User) -> WorkoutPlan | None:
    """The only plan a member may follow: the latest APPROVED one."""
    return db.scalars(
        select(WorkoutPlan)
        .where(WorkoutPlan.member_id == member.id, WorkoutPlan.status == "approved")
        .order_by(WorkoutPlan.revision.desc())
    ).first()


def plan_visible_to_member(plan: WorkoutPlan) -> dict:
    """What a member sees of a plan: items only once approved."""
    if plan.status == "approved":
        return {"id": plan.id, "title": plan.title, "summary": plan.summary, "status": plan.status, "items": plan.items, "disclaimer": DISCLAIMER}
    return {"id": plan.id, "title": plan.title, "status": plan.status, "message": "Pending trainer approval. You can follow this plan once your trainer approves it.", "items": [], "disclaimer": DISCLAIMER}
