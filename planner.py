"""Deterministic planner: assembles a plan from approved templates and library exercises.

Used when no LLM key is set, and as the validated baseline the LLM output is checked against.
Sets, reps and rest come ONLY from an approved template's own prescription, never from the library.
Template items are stored flat: {day, exercise_slug, sets?, reps?, rest_seconds?}.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Exercise, MemberProfile, PlanTemplate
from ..seed_data import LEVEL_RANK


@dataclass
class PlannedItem:
    day: int
    exercise_slug: str
    sets: int | None = None
    reps: str | None = None
    rest_seconds: int | None = None

    def as_dict(self) -> dict:
        return {
            "day": self.day,
            "exercise_slug": self.exercise_slug,
            "sets": self.sets,
            "reps": self.reps,
            "rest_seconds": self.rest_seconds,
        }


@dataclass
class PlanDraft:
    title: str
    summary: str
    source: str
    items: list[PlannedItem] = field(default_factory=list)


def equipment_allowed(profile: MemberProfile, exercise: Exercise) -> bool:
    have = set(profile.equipment or []) | {"bodyweight"}
    return exercise.equipment in have


def _level_ok(profile: MemberProfile, level: str) -> bool:
    return LEVEL_RANK.get(level, 1) <= LEVEL_RANK.get(profile.experience_level, 1)


def training_days(profile: MemberProfile) -> int:
    days = len(profile.available_days or [])
    return max(1, min(days or 3, 5))


def _usable(profile: MemberProfile, template: PlanTemplate, exercises: dict[str, Exercise]) -> bool:
    if not template.is_approved or not _level_ok(profile, template.level):
        return False
    for item in template.items:
        exercise = exercises.get(item["exercise_slug"])
        if exercise is None or not exercise.is_approved or not equipment_allowed(profile, exercise):
            return False
    return True


def choose_template(
    profile: MemberProfile, templates: list[PlanTemplate], exercises: dict[str, Exercise]
) -> PlanTemplate | None:
    """Best approved template whose exercises all fit the member's equipment and level."""
    wanted_days = training_days(profile)
    best: tuple[int, PlanTemplate] | None = None
    for template in templates:
        if not _usable(profile, template, exercises):
            continue
        score = 0
        if template.goal and template.goal == profile.fitness_goal:
            score += 4
        score -= abs(template.days_per_week - wanted_days)
        score -= abs(template.minutes - (profile.workout_minutes or 45)) // 15
        score += LEVEL_RANK.get(template.level, 1)
        if best is None or score > best[0]:
            best = (score, template)
    return best[1] if best else None


def build_plan_from_template(profile: MemberProfile, template: PlanTemplate, source: str = "template") -> PlanDraft:
    wanted_days = training_days(profile)
    items = [
        PlannedItem(
            day=int(entry["day"]),
            exercise_slug=entry["exercise_slug"],
            sets=entry.get("sets"),
            reps=entry.get("reps"),
            rest_seconds=entry.get("rest_seconds"),
        )
        for entry in template.items
        if int(entry["day"]) <= wanted_days
    ]
    days_used = len({item.day for item in items})
    return PlanDraft(
        title=template.name,
        summary=(
            f"A {template.level} plan from the gym's approved template, for {days_used} training day(s) "
            f"of about {profile.workout_minutes or template.minutes} minutes. Your trainer reviews it before you start."
        ),
        source=source,
        items=items,
    )


def fallback_plan(profile: MemberProfile, templates: list[PlanTemplate], exercises: dict[str, Exercise]) -> PlanDraft | None:
    template = choose_template(profile, templates, exercises)
    if template is None:
        return None
    return build_plan_from_template(profile, template, source="fallback")
