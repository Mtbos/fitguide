"""Workout completion, progress entries and simple summaries (completion rate, streak, counts)."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ChatMessage, ProgressEntry, WorkoutPlan, WorkoutSession, utcnow


def mark_session(db: Session, member, plan: WorkoutPlan, plan_day: int, on: dt.date | None = None) -> WorkoutSession | None:
    on = on or dt.date.today()
    existing = db.scalar(
        select(WorkoutSession).where(
            WorkoutSession.member_id == member.id,
            WorkoutSession.plan_id == plan.id,
            WorkoutSession.plan_day == plan_day,
            WorkoutSession.completed_on == on,
        )
    )
    if existing:
        return existing
    session = WorkoutSession(gym_id=member.gym_id, member_id=member.id, plan_id=plan.id, plan_day=plan_day, completed_on=on, created_at=utcnow())
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def current_streak(dates: set[dt.date], today: dt.date) -> int:
    """Consecutive days with a session, ending today or yesterday."""
    if not dates:
        return 0
    day = today if today in dates else today - dt.timedelta(days=1)
    streak = 0
    while day in dates:
        streak += 1
        day -= dt.timedelta(days=1)
    return streak


def summary_for(db: Session, member, plan: WorkoutPlan | None, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    sessions = list(db.scalars(select(WorkoutSession).where(WorkoutSession.member_id == member.id)))
    dates = {s.completed_on for s in sessions}
    entries = list(db.scalars(select(ProgressEntry).where(ProgressEntry.member_id == member.id)))
    planned_days = len({item["day"] for item in plan.items}) if plan and plan.status == "approved" else 0
    window_start = today - dt.timedelta(days=27)
    done_in_window = len({s.completed_on for s in sessions if window_start <= s.completed_on <= today})
    planned_in_window = planned_days * 4
    rate = min(100, round(100 * done_in_window / planned_in_window)) if planned_in_window else 0
    return {
        "completed_workouts": len(sessions),
        "streak_days": current_streak(dates, today),
        "completion_rate_last_28_days": rate,
        "progress_entries": len(entries),
        "planned_days_per_week": planned_days,
    }
