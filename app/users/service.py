from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.users.models import User, UserSession
from app.users.schemas import RegisterRequest, LoginRequest
from app.users.security import (
    hash_password, verify_password, generate_token, hash_token
)


SESSION_TTL = 3600


def register(db: Session, data: RegisterRequest) -> User:
    user = User(
        email=data.email.lower(),
        name=data.name,
        password_hash=hash_password(data.password),
        role="CUSTOMER",
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(409, "Email already registered")
        raise

    return user


def login(db: Session, data: LoginRequest) -> str:
    user = db.scalar(
        select(User).where(User.email == data.email.lower())
    )

    if (
        not user
        or not verify_password(data.password, user.password_hash)
        or not user.is_active
    ):
        raise HTTPException(401, "Invalid credentials")

    token = generate_token()

    db.add(UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=datetime.now(timezone.utc)
        + timedelta(seconds=SESSION_TTL),
    ))

    db.commit()

    return token


def logout(db: Session, session: UserSession):
    db.delete(session)
    db.commit()