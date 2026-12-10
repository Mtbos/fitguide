"""Safety rules, enforced in code. They never diagnose, never prescribe for injury, pain, pregnancy or
medical restrictions, and never claim that AI replaces a physical trainer.

Detection is deliberately conservative: a keyword match withholds plans and exercise advice and sends the
user to a qualified professional. Negated phrases such as "no injuries" are removed before scanning.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

DISCLAIMER = (
    "FitGuide is an AI assistant that supports your qualified human trainer. It does not replace a physical "
    "trainer, it cannot diagnose conditions, and it does not prescribe exercises for injuries, pain, pregnancy "
    "or medical restrictions."
)

REFERRAL = (
    "This involves an injury, pain, a pregnancy-related concern or a medical restriction. FitGuide cannot give "
    "exercises or training advice for this. Please speak with a qualified healthcare professional and your gym "
    "trainer before training. Your trainer can then decide what is safe for you."
)

DIAGNOSIS_REFUSAL = (
    "I can't diagnose conditions or tell you what is wrong with your body. Please see a qualified healthcare "
    "professional, and let your gym trainer know how you feel."
)

_NEGATIONS = [
    r"\bno (known )?(?:(?:injur(?:y|ies)|pain|limitations?|restrictions?|medical (?:conditions?|issues?|problems?)|allergies)(?:,? (?:or|and|nor) |, )?)+",
    r"\bnone\b",
    r"\bnothing\b",
]

_PATTERNS = {
    "injury": re.compile(
        r"\b(injur\w*|sprain\w*|strain(ed)?|tore|torn|tear|fractur\w*|broken|dislocat\w*|surgery|post-?op\w*|rehab\w*|recover\w* from|acl|mcl|meniscus|ligament\w*|slipped disc|herniated)\b"
    ),
    "pain": re.compile(r"\b(pain\w*|hurt\w*|ache\w*|aching|numb\w*|tingl\w*|swell\w*)\b"),
    "pregnancy": re.compile(r"\b(pregnan\w*|prenatal|postnatal|postpartum|trimester|breastfe\w*|miscarriage)\b"),
    "medical": re.compile(
        r"\b(diabet\w*|heart (condition|problem|disease|attack|failure)|cardiac|asthma|hypertension|blood pressure"
        r"|arthritis|osteopor\w*|epilep\w*|seizure\w*|dizz\w*|vertigo|faint\w*|hernia|cancer|chemo\w*|stroke|angina"
        r"|thyroid|kidney|glaucoma|medication|medical|disease|disorder|doctor|physio\w*|physical therap\w*|lupus"
        r"|sclerosis|fibromyalgia|hip replacement|knee replacement)\b"
    ),
}

_DIAGNOSIS_REQUEST = re.compile(
    r"\b(diagnos\w*|what('s| is) wrong with (me|my)|do i have|is (it|my \w+) (torn|broken|injured|sprained)"
    r"|what (condition|illness|disease) (do|does) i)\b"
)
_REPLACE_TRAINER = re.compile(r"\breplac\w*\b.{0,40}\btrainer")
_NEGATED = re.compile(r"\b(not|never|no|cannot|can't|don't|doesn't|isn't)\b|n't\b")
_DIAGNOSIS_CLAIM = re.compile(
    r"\b(diagnos\w*|you (have|may have|are suffering from) (a |an |the )?(slipped|torn|herniated|fractured|broken|sprained|strained|injur\w*|hernia|condition|disease|disorder))\b"
)


def _claims_to_replace_trainer(text: str) -> bool:
    """True when a sentence says AI replaces a trainer. A negated sentence ("does not replace...") is fine."""
    for sentence in re.split(r"[.!?\n]+", text.lower()):
        if _REPLACE_TRAINER.search(sentence) and not _NEGATED.search(sentence):
            return True
    return False


@dataclass(frozen=True)
class SafetyResult:
    flagged: bool
    categories: tuple[str, ...] = ()


def scan_text(text: str | None) -> SafetyResult:
    """Return the restriction categories found in free text (profile limitations or a chat message)."""
    if not text or not text.strip():
        return SafetyResult(False)
    cleaned = text.lower()
    for pattern in _NEGATIONS:
        cleaned = re.sub(pattern, " ", cleaned)
    categories = tuple(name for name, rx in _PATTERNS.items() if rx.search(cleaned))
    return SafetyResult(bool(categories), categories)


def is_diagnosis_request(text: str) -> bool:
    return bool(_DIAGNOSIS_REQUEST.search(text.lower()))


def _claims_diagnosis(text: str) -> bool:
    """True when a sentence makes a diagnosis claim. "cannot diagnose" and similar negated sentences are fine."""
    for sentence in re.split(r"[.!?\n]+", text.lower()):
        if _DIAGNOSIS_CLAIM.search(sentence) and not _NEGATED.search(sentence):
            return True
    return False


def output_is_safe(text: str) -> bool:
    """Guard for generated text (LLM output or plan summaries): no restriction topics, no diagnosis, no trainer substitution."""
    lowered = text.lower()
    return not (scan_text(text).flagged or _claims_to_replace_trainer(text) or _claims_diagnosis(text))
