"""Shared objects (database, AI, search) and the "who is calling?" check.

Routes receive these through FastAPI's dependency injection, so tests can swap in fakes.
"""
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import Paper, SessionToken, User
from app.database.session import Database
from app.errors import AuthError, ConflictError, NotFoundError
from app.rate_limit import limiter
from app.security import hash_token
from app.services.embedding import Embedder
from app.services.gemini_service import GeminiService
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore


@dataclass
class Container:
    settings: Settings
    db: Database
    llm: GeminiService
    embedder: Embedder
    store: VectorStore
    retriever: Retriever
    rag: RagPipeline


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_session(container: Container = Depends(get_container)):
    yield from container.db.dependency()


bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> User:
    if credentials is None:
        raise AuthError()
    record = session.get(SessionToken, hash_token(credentials.credentials))
    if record is None:
        raise AuthError()
    expires = record.expires_at
    if expires.tzinfo is None:  # SQLite forgets the time zone
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        session.delete(record)
        session.commit()
        raise AuthError("Your session has expired. Please sign in again.")
    user = session.get(User, record.user_id)
    if user is None:
        raise AuthError()
    return user


def ai_user(
    user: User = Depends(current_user), container: Container = Depends(get_container)
) -> User:
    """A signed-in user who is within the limit for expensive AI calls."""
    limiter.check(f"ai:{user.id}", container.settings.ai_rate_per_minute)
    return user


def owned_paper(session: Session, user: User, paper_id: str) -> Paper:
    """Fetch a paper only if it belongs to this user (others look like "not found")."""
    paper = session.scalar(select(Paper).where(Paper.id == paper_id, Paper.user_id == user.id))
    if paper is None:
        raise NotFoundError("Paper not found.")
    return paper


def ready_papers(session: Session, user: User, paper_ids: list[str]) -> list[Paper]:
    papers = [owned_paper(session, user, pid) for pid in dict.fromkeys(paper_ids)]
    if any(p.status != "ready" for p in papers):
        raise ConflictError("Every selected paper must finish processing first.")
    return papers
