import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_roles
from ..models import ChatMessage, Exercise, MemberProfile, ProgressEntry, User, WorkoutPlan
from ..safety import DISCLAIMER, scan_text
from ..schemas import ChatIn, CompleteIn, ProfileIn, ProgressIn
from ..services import chat as chat_service
from ..services import chat_store, plans as plan_service, progress as progress_service

router = APIRouter(prefix="/api/member", tags=["member"])
member_only = require_roles("member")


def _profile_out(profile: MemberProfile | None, user: User) -> dict:
    if profile is None:
        return {"user_id": user.id, "full_name": user.full_name, "age": None, "fitness_goal": "general_fitness",
                "experience_level": "beginner", "available_days": [], "workout_minutes": 45,
                "equipment": ["bodyweight"], "limitations": "", "consent_trainer_view": False, "complete": False}
    return {"user_id": user.id, "full_name": user.full_name, "age": profile.age, "fitness_goal": profile.fitness_goal,
            "experience_level": profile.experience_level, "available_days": profile.available_days,
            "workout_minutes": profile.workout_minutes, "equipment": profile.equipment, "limitations": profile.limitations,
            "consent_trainer_view": profile.consent_trainer_view, "complete": True}


def _profile(db: Session, user: User) -> MemberProfile | None:
    return db.scalar(select(MemberProfile).where(MemberProfile.user_id == user.id, MemberProfile.gym_id == user.gym_id))


@router.get("/profile")
def get_profile(user: User = Depends(member_only), db: Session = Depends(get_db)):
    return _profile_out(_profile(db, user), user)


@router.put("/profile")
def put_profile(body: ProfileIn, user: User = Depends(member_only), db: Session = Depends(get_db)):
    profile = _profile(db, user)
    if profile is None:
        profile = MemberProfile(gym_id=user.gym_id, user_id=user.id)
        db.add(profile)
    for field, value in body.model_dump().items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return _profile_out(profile, user)


@router.get("/exercises")
def exercises(user: User = Depends(member_only), db: Session = Depends(get_db)):
    """The gym's approved library. Sets, reps and rest are never included here."""
    rows = db.scalars(select(Exercise).where(Exercise.gym_id == user.gym_id, Exercise.is_approved.is_(True)).order_by(Exercise.name))
    return [{"slug": e.slug, "name": e.name, "muscle_group": e.muscle_group, "equipment": e.equipment, "level": e.level, "explanation": e.explanation} for e in rows]


@router.post("/plans/generate", status_code=201)
def generate(user: User = Depends(member_only), db: Session = Depends(get_db)):
    profile = _profile(db, user)
    if profile is None:
        raise HTTPException(422, "Complete your profile before asking for a plan")
    plan = plan_service.generate_plan(db, user, profile, requested_by=user)
    return {**plan_service.plan_visible_to_member(plan), "source": plan.source}


@router.get("/plans")
def list_plans(user: User = Depends(member_only), db: Session = Depends(get_db)):
    plans = db.scalars(select(WorkoutPlan).where(WorkoutPlan.member_id == user.id, WorkoutPlan.gym_id == user.gym_id).order_by(WorkoutPlan.revision.desc()))
    return [plan_service.plan_visible_to_member(p) | {"revision": p.revision, "created_at": p.created_at.isoformat()} for p in plans]


@router.get("/plans/current")
def current_plan(user: User = Depends(member_only), db: Session = Depends(get_db)):
    plan = plan_service.followable_plan(db, user)
    if plan is None:
        pending = db.scalars(select(WorkoutPlan).where(WorkoutPlan.member_id == user.id, WorkoutPlan.status == "pending")).first()
        if pending:
            return plan_service.plan_visible_to_member(pending)
        return {"status": "none", "message": "No approved plan yet. Ask FitGuide for a plan to send to your trainer.", "items": [], "disclaimer": DISCLAIMER}
    return plan_service.plan_visible_to_member(plan)


@router.post("/plans/{plan_id}/complete", status_code=201)
def complete(plan_id: int, body: CompleteIn, user: User = Depends(member_only), db: Session = Depends(get_db)):
    plan = db.get(WorkoutPlan, plan_id)
    if plan is None or plan.gym_id != user.gym_id or plan.member_id != user.id:
        raise HTTPException(404, "Plan not found")
    if plan.status != "approved":
        raise HTTPException(403, "This plan is pending trainer approval, so it cannot be followed yet")
    if body.plan_day not in {item["day"] for item in plan.items}:
        raise HTTPException(422, "That day is not in this plan")
    session = progress_service.mark_session(db, user, plan, body.plan_day)
    return {"id": session.id, "plan_day": session.plan_day, "completed_on": session.completed_on.isoformat()}


@router.post("/progress", status_code=201)
def add_progress(body: ProgressIn, user: User = Depends(member_only), db: Session = Depends(get_db)):
    entry_date = dt.date.fromisoformat(body.entry_date) if body.entry_date else dt.date.today()
    entry = ProgressEntry(gym_id=user.gym_id, member_id=user.id, entry_date=entry_date, weight_kg=body.weight_kg,
                          energy=body.energy, notes=body.notes, created_at=dt.datetime.now(dt.timezone.utc))
    db.add(entry)
    db.commit()
    return {"id": entry.id, "entry_date": entry.entry_date.isoformat()}


@router.get("/progress")
def list_progress(user: User = Depends(member_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(ProgressEntry).where(ProgressEntry.member_id == user.id, ProgressEntry.gym_id == user.gym_id).order_by(ProgressEntry.entry_date.desc()))
    return [{"id": r.id, "entry_date": r.entry_date.isoformat(), "weight_kg": r.weight_kg, "energy": r.energy, "notes": r.notes} for r in rows]


@router.get("/summary")
def summary(user: User = Depends(member_only), db: Session = Depends(get_db)):
    plan = plan_service.followable_plan(db, user)
    return progress_service.summary_for(db, user, plan)


@router.get("/plans/history")
def plan_history(user: User = Depends(member_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(WorkoutPlan).where(WorkoutPlan.member_id == user.id, WorkoutPlan.gym_id == user.gym_id).order_by(WorkoutPlan.revision.desc()))
    return [{"id": p.id, "revision": p.revision, "status": p.status, "title": p.title, "created_at": p.created_at.isoformat()} for p in rows]


@router.post("/chat")
def chat(body: ChatIn, user: User = Depends(member_only), db: Session = Depends(get_db)):
    library = list(db.scalars(select(Exercise).where(Exercise.gym_id == user.gym_id, Exercise.is_approved.is_(True))))
    profile = _profile(db, user)
    limitations = profile.limitations if profile else ""
    reply = chat_service.answer_question(body.question, library, limitations)
    chat_store.record(db, user.gym_id, user.id, "member", body.question, reply.category)
    chat_store.record(db, user.gym_id, user.id, "assistant", reply.answer, reply.category)
    return {"answer": reply.answer, "safety_category": reply.category, "exercise_slugs": reply.exercise_slugs, "disclaimer": DISCLAIMER}
