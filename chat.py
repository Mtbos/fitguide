"""Member Q&A: answers from the gym library with safety guardrails.

Order of checks: diagnosis requests and restriction topics are refused before anything else is read.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..models import Exercise
from ..safety import DIAGNOSIS_REFUSAL, REFERRAL, is_diagnosis_request, output_is_safe, scan_text
from . import llm

_STOP = {"the", "a", "an", "is", "are", "for", "to", "how", "what", "do", "i", "my", "me", "should", "can", "best", "of", "and", "with", "on", "in", "it", "some", "good", "exercise", "exercises", "workout"}


@dataclass
class ChatReply:
    answer: str
    category: str | None = None
    exercise_slugs: list[str] = field(default_factory=list)


def _keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in _STOP}


def answer_question(question: str, library: list[Exercise], profile_limitations: str = "") -> ChatReply:
    # 1. Diagnosis requests are refused outright.
    if is_diagnosis_request(question):
        return ChatReply(DIAGNOSIS_REFUSAL, category="diagnosis")
    # 2. Restriction topics in the question withhold exercise advice.
    scan = scan_text(question)
    if scan.flagged:
        return ChatReply(REFERRAL, category="restriction:" + ",".join(scan.categories))
    # The profile's own restrictions also block advice, even for an unrelated question.
    if scan_text(profile_limitations).flagged:
        return ChatReply(REFERRAL, category="profile_restriction")

    words = _keywords(question)
    scored: list[tuple[int, Exercise]] = []
    for ex in library:
        haystack = _keywords(f"{ex.name} {ex.muscle_group} {ex.equipment} {ex.level} {ex.explanation}")
        score = len(words & haystack) + (3 if words & _keywords(ex.name) else 0)
        if score:
            scored.append((score, ex))
    scored.sort(key=lambda pair: -pair[0])
    top = [ex for _, ex in scored[:3]]

    if llm.llm_enabled() and top:
        payload = {
            "question": question,
            "library": [
                {"slug": ex.slug, "name": ex.name, "muscle_group": ex.muscle_group, "equipment": ex.equipment, "explanation": ex.explanation}
                for ex in top
            ],
        }
        out = llm.generate_chat_answer(payload, {ex.slug for ex in library})
        if out and output_is_safe(out.answer):
            return ChatReply(out.answer, None, out.exercise_slugs)

    if not top:
        return ChatReply(
            "I can only answer from the gym's exercise library, and I could not find a match for that question. "
            "Try asking about a specific exercise, a muscle group or the equipment you have. Your trainer can help with anything else. "
            "FitGuide supports your trainer and does not replace them.",
            category="no_match",
        )

    lines = [f"{ex.name} ({ex.muscle_group.replace('_', ' ')}, {ex.level}): {ex.explanation}" for ex in top]
    answer = "Here is what the gym library says:\n\n" + "\n\n".join(lines) + (
        "\n\nYour trainer supervises your training, so check any new exercise with them."
    )
    if not output_is_safe(answer):
        return ChatReply(REFERRAL, category="output_guard")
    return ChatReply(answer, None, [ex.slug for ex in top])
