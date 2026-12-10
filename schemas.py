"""Request and response shapes. Pydantic validates every input at the edge."""
from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

FITNESS_GOALS = {"general_fitness", "strength", "fat_loss", "mobility", "endurance"}
LEVELS = {"beginner", "intermediate", "advanced"}
DAY_ORDER = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAYS = set(DAY_ORDER)
EQUIPMENT = {"bodyweight", "dumbbell", "kettlebell", "resistance_band", "barbell", "machine", "cable", "pull_up_bar", "cardio_machine"}


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    gym_id: int
    gym_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileIn(BaseModel):
    age: int | None = Field(default=None, ge=13, le=99)
    fitness_goal: str = "general_fitness"
    experience_level: str = "beginner"
    available_days: list[str] = Field(default_factory=list, max_length=7)
    workout_minutes: int = Field(default=45, ge=10, le=120)
    equipment: list[str] = Field(default_factory=lambda: ["bodyweight"], max_length=12)
    limitations: str = Field(default="", max_length=1000)
    consent_trainer_view: bool = False

    @field_validator("fitness_goal")
    @classmethod
    def _goal(cls, v: str) -> str:
        if v not in FITNESS_GOALS:
            raise ValueError("Unknown fitness goal")
        return v

    @field_validator("experience_level")
    @classmethod
    def _level(cls, v: str) -> str:
        if v not in LEVELS:
            raise ValueError("Unknown experience level")
        return v

    @field_validator("available_days")
    @classmethod
    def _days(cls, v: list[str]) -> list[str]:
        if any(d not in DAYS for d in v):
            raise ValueError("Unknown day")
        return sorted(set(v), key=DAY_ORDER.index)

    @field_validator("equipment")
    @classmethod
    def _equipment(cls, v: list[str]) -> list[str]:
        if any(e not in EQUIPMENT for e in v):
            raise ValueError("Unknown equipment")
        return sorted(set(v) | {"bodyweight"})


class ProfileOut(ProfileIn):
    id: int | None = None
    user_id: int
    full_name: str = ""


class CompleteIn(BaseModel):
    plan_day: int = Field(ge=1, le=7)


class ProgressIn(BaseModel):
    entry_date: str | None = None
    weight_kg: float | None = Field(default=None, ge=20, le=400)
    energy: int | None = Field(default=None, ge=1, le=5)
    notes: str = Field(default="", max_length=500)


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class PlanEditItem(BaseModel):
    day: int = Field(ge=1, le=7)
    exercise_slug: str = Field(min_length=1, max_length=80)
    sets: int | None = Field(default=None, ge=1, le=10)
    reps: str | None = Field(default=None, max_length=20)
    rest_seconds: int | None = Field(default=None, ge=0, le=600)


class PlanEditIn(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    items: list[PlanEditItem] = Field(min_length=1, max_length=60)
    note: str = Field(default="", max_length=500)


class ReviewIn(BaseModel):
    note: str = Field(default="", max_length=500)
