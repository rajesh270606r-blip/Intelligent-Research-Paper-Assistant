"""FastAPI entry point.   Start with:  uvicorn app.main:app --reload"""
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import update
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import Settings, get_settings
from app.database import models
from app.database.session import Database, run_migrations
from app.dependencies import Container
from app.errors import AppError
from app.routes import auth, health, papers, research
from app.services.embedding import build_embedder
from app.services.gemini_service import GeminiService
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore

logger = logging.getLogger("app")


class BodyLimitMiddleware:
    """Reject oversized requests while they arrive, before they are saved anywhere."""

    def __init__(self, app, max_bytes: int):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        declared = headers.get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.max_bytes:
            response = JSONResponse({"detail": "The request is too large."}, status_code=413)
            return await response(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                return {"type": "http.disconnect"}
            return message

        await self.app(scope, limited_receive, send)


def build_container(settings: Settings) -> Container:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    db = Database(settings.database_url)
    llm = GeminiService(settings)
    embedder = build_embedder(settings, llm.client)
    store = VectorStore(
        f"{settings.embedding_provider}:{embedder.name}",
        url=settings.qdrant_url,
        path=str(settings.qdrant_path),
    )
    retriever = Retriever(embedder, store)
    return Container(settings, db, llm, embedder, store, retriever, RagPipeline(retriever, llm, settings))


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.container = container or build_container(settings)
        db = app.state.container.db
        run_migrations(settings.database_url)
        with db.session() as session:  # papers interrupted by a restart can be uploaded again
            session.execute(
                update(models.Paper)
                .where(models.Paper.status == "processing")
                .values(status="failed", error="Interrupted by a server restart. Upload it again.")
            )
            session.commit()
        yield
        app.state.container.store.close()
        db.engine.dispose()

    docs = settings.enable_api_docs
    app = FastAPI(
        title="Intelligent Research Assistant",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )

    @app.middleware("http")
    async def log_and_protect(request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("[%s] Unhandled error", request_id)
            response = JSONResponse({"detail": "Something went wrong on the server."}, status_code=500)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        logger.info(
            "[%s] %s %s -> %s in %.0f ms", request_id, request.method, request.url.path,
            response.status_code, (time.perf_counter() - started) * 1000,
        )
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code, headers=headers)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(BodyLimitMiddleware, max_bytes=(settings.max_upload_mb + 1) * 1024 * 1024)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[h.strip() for h in settings.allowed_hosts.split(",") if h.strip()],
    )

    for module in (health, auth, papers, research):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
