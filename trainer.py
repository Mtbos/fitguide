from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_roles
from ..models import Exercise, MemberProfile, ProgressEntry, User, WorkoutPlan
from ..schemas import PlanEditIn, ReviewIn
from ..services import plans as plan_service
from ..services import progress as progress_service
from ..safety import DISCLAIMER

router = APIRouter(prefix="/api/trainer", tags=["trainer"])
staff = require_roles("trainer", "admin")

NO_CONSENT = "This member has not given consent for their trainer to view their profile."


def _member(db: Session, staff_user: User, member_id: int) -> User:
    """Members of the caller's own gym only. Anyone else looks like a missing record."""
    member = db.get(User, member_id)
    if member is None or member.gym_id != staff_user.gym_id or member.role != "member":
        raise HTTPException(404, "Member not found")
    return member


def _profile(db: Session, member: User) -> MemberProfile | None:
    return db.scalar(select(MemberProfile).where(MemberProfile.user_id == member.id, MemberProfile.gym_id == member.gym_id))


def _consented(db: Session, member: User) -> bool:
    profile = _profile(db, member)
    return bool(profile and profile.consent_trainer_view)


def _plan_out(plan: WorkoutPlan) -> dict:
    return {"id": plan.id, "member_id": plan.member_id, "title": plan.title, "summary": plan.summary, "status": plan.status,
            "source": plan.source, "revision": plan.revision, "items": plan.items, "trainer_note": plan.trainer_note}


def _own_plan(db: Session, staff_user: User, plan_id: int) -> WorkoutPlan:
    plan = db.get(WorkoutPlan, plan_id)
    if plan is None or plan.gym_id != staff_user.gym_id:
        raise HTTPException(404, "Plan not found")
    member = db.get(User, plan.member_id)
    if member is None or not _consented(db, member):
        # Plans of members who have not consented cannot be viewed or changed by a trainer.
        raise HTTPException(403, NO_CONSENT)
    return plan


@router.get("/exercises")
def library(user: User = Depends(staff), db: Session = Depends(get_db)):
    """The gym's approved library for plan editing. Sets, reps and rest are never part of the library."""
    rows = db.scalars(select(Exercise).where(Exercise.gym_id == user.gym_id, Exercise.is_approved.is_(True)).order_by(Exercise.name))
    return [{"slug": e.slug, "name": e.name, "muscle_group": e.muscle_group, "equipment": e.equipment, "level": e.level, "explanation": e.explanation} for e in rows]


@router.get("/members")
def list_members(user: User = Depends(staff), db: Session = Depends(get_db)):
    members = db.scalars(select(User).where(User.gym_id == user.gym_id, User.role == "member").order_by(User.full_name))
    out = []
    for m in members:
        consented = _consented(db, m)
        pending = db.scalar(select(WorkoutPlan).where(WorkoutPlan.member_id == m.id, WorkoutPlan.status == "pending"))
        out.append({"id": m.id, "full_name": m.full_name, "consent_trainer_view": consented,
                    "pending_plan": bool(pending) if consented else None})
    return out


@router.get("/members/{member_id}")
def member_detail(member_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    member = _member(db, user, member_id)
    if not _consented(db, member):
        raise HTTPException(403, NO_CONSENT)
    profile = _profile(db, member)
    plans = db.scalars(select(WorkoutPlan).where(WorkoutPlan.member_id == member.id, WorkoutPlan.gym_id == user.gym_id).order_by(WorkoutPlan.revision.desc()))
    return {
        "id": member.id,
        "full_name": member.full_name,
        "profile": {"age": profile.age, "fitness_goal": profile.fitness_goal, "experience_level": profile.experience_level,
                    "available_days": profile.available_days, "workout_minutes": profile.workout_minutes,
                    "equipment": profile.equipment, "limitations": profile.limitations} if profile else None,
        "plans": [_plan_out(p) for p in plans],
        "summary": progress_service.summary_for(db, member, plan_service.followable_plan(db, member)),
    }


@router.get("/members/{member_id}/progress")
def member_progress(member_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    member = _member(db, user, member_id)
    if not _consented(db, member):
        raise HTTPException(403, NO_CONSENT)
    rows = db.scalars(select(ProgressEntry).where(ProgressEntry.member_id == member.id, ProgressEntry.gym_id == user.gym_id).order_by(ProgressEntry.entry_date.desc()))
    return [{"entry_date": r.entry_date.isoformat(), "weight_kg": r.weight_kg, "energy": r.energy, "notes": r.notes} for r in rows]


@router.get("/plans/pending")
def pending(user: User = Depends(staff), db: Session = Depends(get_db)):
    rows = db.scalars(select(WorkoutPlan).where(WorkoutPlan.gym_id == user.gym_id, WorkoutPlan.status == "pending").order_by(WorkoutPlan.created_at))
    out = []
    for p in rows:
        member = db.get(User, p.member_id)
        if member and _consented(db, member):
            out.append(_plan_out(p) | {"member_name": member.full_name})
    return out


@router.post("/members/{member_id}/plans/generate", status_code=201)
def generate_for_member(member_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    member = _member(db, user, member_id)
    if not _consented(db, member):
        raise HTTPException(403, NO_CONSENT)
    profile = _profile(db, member)
    if profile is None:
        raise HTTPException(422, "The member has no profile yet")
    plan = plan_service.generate_plan(db, member, profile, requested_by=user)
    return _plan_out(plan)


@router.post("/plans/{plan_id}/approve")
def approve(plan_id: int, body: ReviewIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    plan = _own_plan(db, user, plan_id)
    return _plan_out(plan_service.approve(db, plan, user, body.note))


@router.post("/plans/{plan_id}/reject")
def reject(plan_id: int, body: ReviewIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    plan = _own_plan(db, user, plan_id)
    return _plan_out(plan_service.reject(db, plan, user, body.note))


@router.put("/plans/{plan_id}")
def edit(plan_id: int, body: PlanEditIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    plan = _own_plan(db, user, plan_id)
    items = [item.model_dump() for item in body.items]
    return _plan_out(plan_service.edit(db, plan, user, items, body.title, body.note))
