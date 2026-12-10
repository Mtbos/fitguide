from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Gym, User
from ..schemas import LoginIn, TokenOut, UserOut
from ..security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_out(user: User, db: Session) -> UserOut:
    gym = db.get(Gym, user.gym_id)
    return UserOut(id=user.id, email=user.email, full_name=user.full_name, role=user.role, gym_id=user.gym_id, gym_name=gym.name if gym else "")


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        # Same message for unknown email and wrong password, so accounts cannot be enumerated.
        raise HTTPException(401, "Email or password is not right")
    token = create_access_token(user.id, user.gym_id, user.role)
    return TokenOut(access_token=token, user=user_out(user, db))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    return user_out(user, db)
