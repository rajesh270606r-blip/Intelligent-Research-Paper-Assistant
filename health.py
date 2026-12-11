import logging

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text

from app.dependencies import Container, get_container

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


@router.get("")
def live():
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response, container: Container = Depends(get_container)):
    checks = {}
    for name, check in (
        ("database", lambda: _ping_database(container)),
        ("vector_store", container.store.ping),
    ):
        try:
            check()
            checks[name] = "ok"
        except Exception:
            logger.exception("Health check failed: %s", name)
            checks[name] = "error"
    if "error" in checks.values():
        response.status_code = 503
    checks["gemini"] = "configured" if container.llm.configured else "missing API key"
    return checks


def _ping_database(container: Container) -> None:
    with container.db.session() as session:
        session.execute(text("SELECT 1"))
