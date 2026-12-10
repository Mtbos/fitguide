"""Optional LLM layer. Called ONLY from the backend, and only when LLM_API_KEY is set.

The model must return JSON matching PlanOutput. Its output is validated with Pydantic and every exercise must be
an approved library slug that fits the member's equipment and level. Any failure falls back to the planner.
"""
from __future__ import annotations

import json
import logging

import httpx
from pydantic import BaseModel, Field, ValidationError

from ..config import get_settings

log = logging.getLogger(__name__)


class PlanItemOut(BaseModel):
    day: int = Field(ge=1, le=7)
    exercise_slug: str = Field(min_length=1, max_length=80)
    sets: int | None = Field(default=None, ge=1, le=10)
    reps: str | None = Field(default=None, max_length=20)
    rest_seconds: int | None = Field(default=None, ge=0, le=600)


class PlanOutput(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(min_length=5, max_length=1200)
    items: list[PlanItemOut] = Field(min_length=1, max_length=60)


class ChatOutput(BaseModel):
    answer: str = Field(min_length=1, max_length=1500)
    exercise_slugs: list[str] = Field(default_factory=list, max_length=5)


PLAN_SYSTEM_PROMPT = (
    "You design a short gym workout plan for a supervised member. Use ONLY the exercise slugs in the provided library. "
    "Never invent exercises. Never diagnose. Never prescribe for injuries, pain, pregnancy or medical restrictions. "
    "Do not state that AI replaces a trainer. Return JSON only: {title, summary, items:[{day, exercise_slug, sets?, reps?, rest_seconds?}]}. "
    "Omit sets, reps and rest_seconds unless the library provides them."
)

CHAT_SYSTEM_PROMPT = (
    "You answer general fitness questions for a gym member using ONLY the provided library excerpts. "
    "Never diagnose. Never give exercises for injuries, pain, pregnancy or medical restrictions. "
    "Say that the member's trainer supervises their training. Return JSON only: {answer, exercise_slugs}."
)


def llm_enabled() -> bool:
    return bool(get_settings().llm_api_key)


def _call_json(system: str, user_payload: dict) -> dict | None:
    settings = get_settings()
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user_payload)},
                ],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        log.warning("LLM call failed, falling back: %s", exc)
        return None


def generate_plan(payload: dict, allowed_slugs: set[str]) -> PlanOutput | None:
    raw = _call_json(PLAN_SYSTEM_PROMPT, payload)
    if raw is None:
        return None
    try:
        plan = PlanOutput.model_validate(raw)
    except ValidationError as exc:
        log.warning("LLM plan failed validation: %s", exc)
        return None
    if any(item.exercise_slug not in allowed_slugs for item in plan.items):
        log.warning("LLM plan referenced a non-library exercise; discarded")
        return None
    return plan


def generate_chat_answer(payload: dict, allowed_slugs: set[str]) -> ChatOutput | None:
    raw = _call_json(CHAT_SYSTEM_PROMPT, payload)
    if raw is None:
        return None
    try:
        out = ChatOutput.model_validate(raw)
    except ValidationError:
        return None
    out.exercise_slugs = [slug for slug in out.exercise_slugs if slug in allowed_slugs]
    return out
