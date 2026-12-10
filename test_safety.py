from app.safety import DISCLAIMER, is_diagnosis_request, output_is_safe, scan_text
from app.services.chat import answer_question
from app.models import Exercise


def test_injury_in_limitations_is_flagged():
    assert scan_text("I tore my ACL last year").flagged
    assert "injury" in scan_text("recovering from a shoulder injury").categories


def test_pain_pregnancy_and_medical_are_flagged():
    assert "pain" in scan_text("my knee hurts when I squat").categories
    assert "pregnancy" in scan_text("I am 12 weeks pregnant").categories
    assert "medical" in scan_text("I have type 2 diabetes").categories


def test_negated_phrases_are_not_flagged():
    assert not scan_text("no injuries or pain").flagged
    assert not scan_text("no known limitations").flagged
    assert not scan_text("none").flagged
    assert not scan_text("").flagged


def test_ordinary_goals_are_not_flagged():
    assert not scan_text("I want to get stronger and build muscle").flagged
    assert not scan_text("I like running in the park on weekends").flagged


def test_diagnosis_requests_are_detected():
    assert is_diagnosis_request("Can you diagnose my back pain?")
    assert is_diagnosis_request("Do I have a torn muscle?")
    assert not is_diagnosis_request("How do I do a squat?")


def test_output_guard_blocks_trainer_replacement_claims():
    assert not output_is_safe("FitGuide can replace your personal trainer.")
    assert not output_is_safe("You have a slipped disc, so do this.")
    assert output_is_safe("FitGuide does not replace your trainer. Your trainer supervises you.")
    assert output_is_safe("Keep your back flat and brace your core.")


def test_disclaimer_states_ai_does_not_replace_trainer():
    # The fixed disclaimer names restriction topics on purpose, so it is shown as a constant, never run through the generated-text guard.
    assert "does not replace" in DISCLAIMER
    assert "physical trainer" in DISCLAIMER
    assert "diagnose" in DISCLAIMER and "cannot" in DISCLAIMER


def test_generated_guard_allows_negated_diagnosis_and_replacement_wording():
    assert output_is_safe("FitGuide cannot diagnose conditions. Speak with a qualified professional.")
    assert output_is_safe("This plan does not replace your trainer.")


def _lib():
    return [
        Exercise(gym_id=1, slug="plank", name="Plank", muscle_group="core", equipment="bodyweight", level="beginner",
                 explanation="Hold a straight line on forearms and toes.", is_approved=True),
        Exercise(gym_id=1, slug="bodyweight-squat", name="Bodyweight squat", muscle_group="legs", equipment="bodyweight",
                 level="beginner", explanation="Sit the hips back and stand up again.", is_approved=True),
    ]


def test_chat_refuses_diagnosis():
    reply = answer_question("What is wrong with me, do I have a hernia?", _lib())
    assert reply.category == "diagnosis"
    assert reply.exercise_slugs == []


def test_chat_refers_restriction_topics_without_exercises():
    reply = answer_question("My knee hurts, what exercise should I do?", _lib())
    assert reply.category.startswith("restriction")
    assert reply.exercise_slugs == []
    assert "healthcare professional" in reply.answer


def test_profile_restriction_blocks_unrelated_questions():
    reply = answer_question("What is a good plank?", _lib(), profile_limitations="pregnant")
    assert reply.category == "profile_restriction"
    assert reply.exercise_slugs == []


def test_chat_answers_from_library_for_safe_question():
    reply = answer_question("How do I do a plank?", _lib())
    assert reply.category is None
    assert "plank" in reply.answer.lower()
    assert reply.exercise_slugs and reply.exercise_slugs[0] == "plank"
    assert "supervises" in reply.answer


def test_chat_no_match_does_not_invent_exercises():
    reply = answer_question("What is the capital of France", _lib())
    assert reply.category == "no_match"
    assert reply.exercise_slugs == []
