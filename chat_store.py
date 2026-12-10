"""Stores member chat turns so trainers and admins can review safety refusals later."""
from sqlalchemy.orm import Session

from ..models import ChatMessage, utcnow


def record(db: Session, gym_id: int, member_id: int, role: str, text: str, category: str | None = None) -> None:
    db.add(ChatMessage(gym_id=gym_id, member_id=member_id, role=role, text=text, safety_category=category, created_at=utcnow()))
    db.commit()
