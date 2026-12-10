"""Seed the demo gym: one gym, one trainer, one member, the approved library and templates.

Run: python -m app.seed   (idempotent: safe to run again)
"""
from __future__ import annotations

from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal
from .models import Exercise, Gym, MemberProfile, PlanTemplate, User
from .security import hash_password
from .seed_data import EXERCISES, TEMPLATES

GYM_SLUG = "fitguide-demo"
TRAINER_EMAIL = "trainer@demo.fitguide.app"
MEMBER_EMAIL = "member@demo.fitguide.app"
ADMIN_EMAIL = "admin@demo.fitguide.app"


def _flatten_template(template: dict) -> list[dict]:
    items: list[dict] = []
    for day_index, block in enumerate(template["blocks"], start=1):
        for slug, sets, reps, rest in block:
            items.append({"day": day_index, "exercise_slug": slug, "sets": sets, "reps": reps, "rest_seconds": rest or None})
    return items


def seed() -> dict:
    password = get_settings().demo_password
    db = SessionLocal()
    try:
        gym = db.scalar(select(Gym).where(Gym.slug == GYM_SLUG))
        if gym is None:
            gym = Gym(name="FitGuide Demo Gym", slug=GYM_SLUG)
            db.add(gym)
            db.flush()

        for ex in EXERCISES:
            exists = db.scalar(select(Exercise).where(Exercise.gym_id == gym.id, Exercise.slug == ex["slug"]))
            if exists is None:
                db.add(Exercise(gym_id=gym.id, is_approved=True, **ex))

        for tpl in TEMPLATES:
            exists = db.scalar(select(PlanTemplate).where(PlanTemplate.gym_id == gym.id, PlanTemplate.name == tpl["name"]))
            if exists is None:
                db.add(PlanTemplate(
                    gym_id=gym.id, name=tpl["name"], level=tpl["level"], goal=tpl["goal"], minutes=tpl["minutes"],
                    days_per_week=len(tpl["blocks"]), items=_flatten_template(tpl), is_approved=True,
                ))

        accounts = [
            (ADMIN_EMAIL, "Gym Admin", "admin"),
            (TRAINER_EMAIL, "Alex Trainer", "trainer"),
            (MEMBER_EMAIL, "Jordan Member", "member"),
        ]
        created = {}
        for email, name, role in accounts:
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(gym_id=gym.id, email=email, full_name=name, role=role, password_hash=hash_password(password))
                db.add(user)
                db.flush()
            created[role] = user

        member = created["member"]
        if db.scalar(select(MemberProfile).where(MemberProfile.user_id == member.id)) is None:
            db.add(MemberProfile(
                gym_id=gym.id, user_id=member.id, age=29, fitness_goal="strength", experience_level="beginner",
                available_days=["mon", "wed", "fri"], workout_minutes=45,
                equipment=["bodyweight", "dumbbell", "resistance_band"], limitations="",
                consent_trainer_view=True,
            ))
        db.commit()
        return {"gym": gym.slug, "accounts": [a[0] for a in accounts]}
    finally:
        db.close()


if __name__ == "__main__":
    result = seed()
    print("Seeded FitGuide demo gym:", result["gym"])
    print("Accounts:", ", ".join(result["accounts"]))
    print("Password: the DEMO_PASSWORD env value (default in .env.example)")
