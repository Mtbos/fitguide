"""Test setup: an isolated SQLite database, a fixed JWT secret, and a seeded gym for each test."""
import os
import tempfile

_DB = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_DB}"
os.environ["JWT_SECRET"] = "test-secret-for-the-suite-only-0123456789"
os.environ["LLM_API_KEY"] = ""
os.environ["DEMO_PASSWORD"] = "Test-Password-123"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Gym, MemberProfile, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.seed import seed  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def _database():
    Base.metadata.create_all(engine)
    seed()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def login(client: TestClient, email: str, password: str = "Test-Password-123") -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def member_headers(client):
    return login(client, "member@demo.fitguide.app")


@pytest.fixture
def trainer_headers(client):
    return login(client, "trainer@demo.fitguide.app")


def make_user(email: str, role: str, gym_slug: str = "fitguide-demo", name: str = "Test User") -> int:
    """Create an extra user in the given gym (used for multi-tenancy tests)."""
    db = SessionLocal()
    try:
        gym = db.query(Gym).filter(Gym.slug == gym_slug).one()
        user = User(gym_id=gym.id, email=email, full_name=name, role=role, password_hash=hash_password("Test-Password-123"))
        db.add(user)
        db.flush()
        if role == "member":
            db.add(MemberProfile(gym_id=gym.id, user_id=user.id, consent_trainer_view=False, equipment=["bodyweight"], available_days=["mon", "wed"]))
        db.commit()
        return user.id
    finally:
        db.close()


def make_gym(slug: str) -> None:
    db = SessionLocal()
    try:
        db.add(Gym(name=f"Other {slug}", slug=slug))
        db.commit()
    finally:
        db.close()


def set_profile(user_email: str, **fields) -> None:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == user_email).one()
        profile = db.query(MemberProfile).filter(MemberProfile.user_id == user.id).one()
        for key, value in fields.items():
            setattr(profile, key, value)
        db.commit()
    finally:
        db.close()
