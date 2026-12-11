from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import SessionToken, User
from app.dependencies import Container, bearer, current_user, get_container, get_session
from app.errors import AuthError, ConflictError, ForbiddenError
from app.rate_limit import limiter
from app.schemas.api import LoginRequest, RegisterRequest, TokenOut, UserOut
from app.security import hash_password, hash_token, new_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _limit(request: Request, container: Container) -> None:
    client = request.client.host if request.client else "unknown"
    limiter.check(f"auth:{client}", container.settings.auth_rate_per_minute)


def _issue_token(session: Session, user: User, hours: int) -> TokenOut:
    token = new_token()
    now = datetime.now(timezone.utc)
    session.execute(delete(SessionToken).where(SessionToken.expires_at < now))
    session.add(
        SessionToken(token_hash=hash_token(token), user_id=user.id, expires_at=now + timedelta(hours=hours))
    )
    session.commit()
    return TokenOut(token=token, user=UserOut(id=user.id, email=user.email))


@router.post("/register", response_model=TokenOut, status_code=201)
def register(
    body: RegisterRequest,
    request: Request,
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    _limit(request, container)
    if not container.settings.allow_registration:
        raise ForbiddenError("Registration is disabled.")
    user = User(email=body.email, password_hash=hash_password(body.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ConflictError("An account with this email already exists.")
    return _issue_token(session, user, container.settings.session_hours)


@router.post("/login", response_model=TokenOut)
def login(
    body: LoginRequest,
    request: Request,
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    _limit(request, container)
    user = session.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else None):
        raise AuthError("Wrong email or password.")
    return _issue_token(session, user, container.settings.session_hours)


@router.post("/logout", status_code=204)
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    _: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    session.execute(delete(SessionToken).where(SessionToken.token_hash == hash_token(credentials.credentials)))
    session.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return UserOut(id=user.id, email=user.email)
