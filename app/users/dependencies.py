from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select

from app.core.database import DbSessionDep
from app.users.models import User, UserSession
from app.users.security import hash_token


bearer = HTTPBearer(auto_error=False)


def get_current_session(
    db: DbSessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> UserSession:
    if credentials:
        session = db.scalar(
            select(UserSession).where(
                UserSession.token_hash == hash_token(credentials.credentials),
                UserSession.expires_at > datetime.now(timezone.utc),
            )
        )

        if session and session.user and session.user.is_active:
            return session

    raise HTTPException(
        status_code=401,
        detail="Invalid or expired session",
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentSessionDep = Annotated[UserSession, Depends(get_current_session)]


def get_current_user(session: CurrentSessionDep) -> User:
    return session.user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUserDep) -> User:
    if user.role != "ADMIN":
        raise HTTPException(403, "Forbidden")

    return user


AdminUserDep = Annotated[User, Depends(require_admin)]
