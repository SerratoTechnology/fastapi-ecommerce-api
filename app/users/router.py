from fastapi import APIRouter, Response

from app.core.database import DbSessionDep
from app.users import service
from app.users.schemas import RegisterRequest, LoginRequest, UserResponse, TokenResponse
from app.users.dependencies import CurrentUserDep, CurrentSessionDep


router = APIRouter(tags=["Users & Authentication"])


@router.post("/auth/register", status_code=201, response_model=UserResponse)
def register(data: RegisterRequest, db: DbSessionDep):
    return service.register(db, data)


@router.post("/auth/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSessionDep):
    return TokenResponse(
        access_token=service.login(db, data),
        expires_in=service.SESSION_TTL,
    )


@router.get("/users/me", response_model=UserResponse)
def me(user: CurrentUserDep):
    return user


@router.post("/auth/logout", status_code=204)
def logout(db: DbSessionDep, session: CurrentSessionDep):
    service.logout(db, session)
    return Response(status_code=204)
