"""Access control (roles, gym scope, consent) and the plan approval gate."""
import datetime as dt

from sqlalchemy import select

from app.db import SessionLocal
from app.models import MemberProfile, User, WorkoutPlan
from tests.conftest import login, make_gym, make_user, set_profile


def _member_id(email="member@demo.fitguide.app") -> int:
    db = SessionLocal()
    try:
        return db.query(User).filter(User.email == email).one().id
    finally:
        db.close()


def _generate(client, headers) -> dict:
    response = client.post("/api/member/plans/generate", headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _trainer_pending_plan_id(client, trainer_headers) -> int:
    pending = client.get("/api/trainer/plans/pending", headers=trainer_headers).json()
    assert pending, "expected a pending plan"
    return pending[-1]["id"]


# ---- auth ----

def test_login_wrong_password_and_unknown_email_look_the_same(client):
    a = client.post("/api/auth/login", json={"email": "member@demo.fitguide.app", "password": "wrong-password"})
    b = client.post("/api/auth/login", json={"email": "nobody@demo.fitguide.app", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_protected_routes_need_a_token(client):
    assert client.get("/api/member/profile").status_code == 401
    assert client.get("/api/trainer/members").status_code == 401


def test_garbage_token_is_rejected(client):
    assert client.get("/api/member/profile", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_role_separation(client, member_headers, trainer_headers):
    assert client.get("/api/trainer/members", headers=member_headers).status_code == 403
    assert client.get("/api/member/profile", headers=trainer_headers).status_code == 403


# ---- consent ----

def test_trainer_cannot_view_member_without_consent(client, trainer_headers):
    member_id = _member_id()
    set_profile("member@demo.fitguide.app", consent_trainer_view=False)
    try:
        assert client.get(f"/api/trainer/members/{member_id}", headers=trainer_headers).status_code == 403
        assert client.get(f"/api/trainer/members/{member_id}/progress", headers=trainer_headers).status_code == 403
        listing = client.get("/api/trainer/members", headers=trainer_headers).json()
        assert listing[0]["consent_trainer_view"] is False
        assert listing[0]["pending_plan"] is None
    finally:
        set_profile("member@demo.fitguide.app", consent_trainer_view=True)


def test_trainer_sees_profile_with_consent(client, trainer_headers):
    member_id = _member_id()
    response = client.get(f"/api/trainer/members/{member_id}", headers=trainer_headers)
    assert response.status_code == 200
    assert response.json()["profile"]["fitness_goal"] == "strength"


# ---- gym scoping ----

def test_trainer_of_another_gym_gets_not_found(client):
    make_gym("other-gym")
    make_user("trainer@other.app", "trainer", gym_slug="other-gym", name="Other Trainer")
    other_headers = login(client, "trainer@other.app")
    member_id = _member_id()
    assert client.get(f"/api/trainer/members/{member_id}", headers=other_headers).status_code == 404
    assert client.get("/api/trainer/members", headers=other_headers).json() == []


def test_trainer_cannot_approve_plan_from_another_gym(client, member_headers, trainer_headers):
    make_gym("second-gym")
    make_user("trainer@second.app", "trainer", gym_slug="second-gym", name="Second Trainer")
    second_headers = login(client, "trainer@second.app")
    set_profile("member@demo.fitguide.app", consent_trainer_view=True)
    plan = _generate(client, member_headers)
    assert client.post(f"/api/trainer/plans/{plan['id']}/approve", json={}, headers=second_headers).status_code == 404


def test_member_cannot_read_another_members_plan(client, member_headers):
    make_user("other.member@demo.fitguide.app", "member", name="Other Member")
    other = login(client, "other.member@demo.fitguide.app")
    plan = _generate(client, member_headers)
    assert client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=other).status_code == 404


def test_token_for_deactivated_user_is_rejected(client, member_headers):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "member@demo.fitguide.app").one()
        user.is_active = False
        db.commit()
        assert client.get("/api/member/profile", headers=member_headers).status_code == 401
    finally:
        user.is_active = True
        db.commit()
        db.close()


# ---- approval gate ----

def test_new_plan_is_pending_and_hides_items_from_member(client, member_headers):
    set_profile("member@demo.fitguide.app", consent_trainer_view=True, limitations="")
    plan = _generate(client, member_headers)
    assert plan["status"] == "pending"
    assert plan["items"] == []
    assert "Pending trainer approval" in plan["message"]
    current = client.get("/api/member/plans/current", headers=member_headers).json()
    assert current["status"] == "pending"
    assert current["items"] == []


def test_member_cannot_complete_a_pending_plan(client, member_headers):
    plan = _generate(client, member_headers)
    response = client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=member_headers)
    assert response.status_code == 403
    assert "pending trainer approval" in response.json()["detail"]


def test_approval_unlocks_plan_for_member(client, member_headers, trainer_headers):
    plan = _generate(client, member_headers)
    approved = client.post(f"/api/trainer/plans/{plan['id']}/approve", json={"note": "Looks good"}, headers=trainer_headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    current = client.get("/api/member/plans/current", headers=member_headers).json()
    assert current["status"] == "approved"
    assert len(current["items"]) > 0
    done = client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=member_headers)
    assert done.status_code == 201


def test_rejected_plan_is_never_followable(client, member_headers, trainer_headers):
    plan = _generate(client, member_headers)
    client.post(f"/api/trainer/plans/{plan['id']}/reject", json={"note": "Too hard"}, headers=trainer_headers)
    response = client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=member_headers)
    assert response.status_code == 403


def test_trainer_edit_returns_plan_to_pending(client, member_headers, trainer_headers):
    plan = _generate(client, member_headers)
    client.post(f"/api/trainer/plans/{plan['id']}/approve", json={}, headers=trainer_headers)
    edited_items = [{"day": 1, "exercise_slug": "plank", "sets": 3, "reps": "30 seconds"}]
    response = client.put(f"/api/trainer/plans/{plan['id']}", json={"items": edited_items, "note": "Adjusted"}, headers=trainer_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert client.get("/api/member/plans/current", headers=member_headers).json()["items"] == []


def test_trainer_edit_rejects_exercise_outside_library(client, member_headers, trainer_headers):
    plan = _generate(client, member_headers)
    response = client.put(
        f"/api/trainer/plans/{plan['id']}",
        json={"items": [{"day": 1, "exercise_slug": "made-up-move"}]},
        headers=trainer_headers,
    )
    assert response.status_code == 422


def test_new_plan_supersedes_older_pending_plan(client, member_headers):
    first = _generate(client, member_headers)
    second = _generate(client, member_headers)
    db = SessionLocal()
    try:
        assert db.get(WorkoutPlan, first["id"]).status == "superseded"
        assert db.get(WorkoutPlan, second["id"]).status == "pending"
    finally:
        db.close()


def test_restricted_profile_gets_no_plan(client, member_headers):
    set_profile("member@demo.fitguide.app", limitations="I have a shoulder injury from last year")
    try:
        response = client.post("/api/member/plans/generate", headers=member_headers)
        assert response.status_code == 422
        assert "healthcare professional" in response.json()["detail"]
    finally:
        set_profile("member@demo.fitguide.app", limitations="")


# ---- progress ----

def test_completion_and_summary(client, member_headers, trainer_headers):
    plan = _generate(client, member_headers)
    client.post(f"/api/trainer/plans/{plan['id']}/approve", json={}, headers=trainer_headers)
    assert client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=member_headers).status_code == 201
    # Same day twice counts once.
    client.post(f"/api/member/plans/{plan['id']}/complete", json={"plan_day": 1}, headers=member_headers)
    summary = client.get("/api/member/summary", headers=member_headers).json()
    assert summary["completed_workouts"] >= 1
    assert summary["streak_days"] >= 1
    assert 0 <= summary["completion_rate_last_28_days"] <= 100


def test_progress_entry_round_trip(client, member_headers):
    response = client.post("/api/member/progress", json={"weight_kg": 80.5, "energy": 4, "notes": "Good session"}, headers=member_headers)
    assert response.status_code == 201
    rows = client.get("/api/member/progress", headers=member_headers).json()
    assert any(r["weight_kg"] == 80.5 for r in rows)


def test_streak_logic():
    from app.services.progress import current_streak
    today = dt.date(2026, 12, 10)
    assert current_streak({today, today - dt.timedelta(days=1), today - dt.timedelta(days=2)}, today) == 3
    assert current_streak({today - dt.timedelta(days=1)}, today) == 1
    assert current_streak({today - dt.timedelta(days=3)}, today) == 0


# ---- library and prescription rules ----

def test_library_hides_prescriptions(client, member_headers):
    rows = client.get("/api/member/exercises", headers=member_headers).json()
    assert rows and all("sets" not in row and "reps" not in row and "rest_seconds" not in row for row in rows)


def test_template_plan_carries_its_own_prescription_and_only_fits_equipment(client, member_headers, trainer_headers):
    set_profile("member@demo.fitguide.app", equipment=["bodyweight", "dumbbell", "resistance_band"], experience_level="beginner", available_days=["mon", "wed", "fri"])
    plan = _generate(client, member_headers)
    assert plan["source"] == "fallback"
    for item in plan["items"] or client.get("/api/trainer/plans/pending", headers=trainer_headers).json()[-1]["items"]:
        assert item["sets"] is None or isinstance(item["sets"], int)
    pending = client.get("/api/trainer/plans/pending", headers=trainer_headers).json()
    plan_items = [p for p in pending if p["id"] == plan["id"]][0]["items"]
    assert plan_items, "template plan should have items"
    assert any(item["sets"] for item in plan_items), "template prescriptions are kept"
    allowed = {"bodyweight", "dumbbell", "resistance_band"}
    library = {row["slug"]: row["equipment"] for row in client.get("/api/member/exercises", headers=member_headers).json()}
    assert all(library[item["exercise_slug"]] in allowed for item in plan_items)


def test_plan_limits_days_to_available_days(client, member_headers, trainer_headers):
    set_profile("member@demo.fitguide.app", available_days=["mon", "wed"], experience_level="beginner")
    plan = _generate(client, member_headers)
    pending = [p for p in client.get("/api/trainer/plans/pending", headers=trainer_headers).json() if p["id"] == plan["id"]][0]
    assert {item["day"] for item in pending["items"]} <= {1, 2}
    set_profile("member@demo.fitguide.app", available_days=["mon", "wed", "fri"])


def test_trainer_can_read_library_and_member_cannot_use_trainer_routes(client, member_headers, trainer_headers):
    rows = client.get("/api/trainer/exercises", headers=trainer_headers)
    assert rows.status_code == 200 and len(rows.json()) > 0
    assert client.get("/api/trainer/exercises", headers=member_headers).status_code == 403
