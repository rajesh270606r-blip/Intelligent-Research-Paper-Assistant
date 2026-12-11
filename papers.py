import hashlib
import re
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import Analysis, Chunk, Paper, User, new_id
from app.dependencies import Container, current_user, get_container, get_session, owned_paper
from app.errors import ConflictError, InvalidPDFError, PayloadTooLargeError
from app.rate_limit import limiter
from app.schemas.api import ChunkOut, PaperOut, PaperPage, PaperUpdate
from app.services.ingestion import json_path, pdf_path, process_paper

router = APIRouter(prefix="/papers", tags=["papers"])


def _display_name(filename: str | None) -> str:
    name = re.split(r"[\\/]", filename or "")[-1]
    return re.sub(r"[\x00-\x1f]", "", name).strip()[:255]


@router.post("", response_model=PaperOut, status_code=202)
def upload_paper(
    file: UploadFile,
    background: BackgroundTasks,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    settings = container.settings
    limiter.check(f"upload:{user.id}", settings.upload_rate_per_minute)
    name = _display_name(file.filename)
    if not name.lower().endswith(".pdf"):
        raise InvalidPDFError("Only .pdf files are accepted.")
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(f"The file is larger than {settings.max_upload_mb} MB.")
    if b"%PDF-" not in data[:1024]:
        raise InvalidPDFError("The file content is not a PDF.")

    digest = hashlib.sha256(data).hexdigest()
    existing = session.scalar(select(Paper).where(Paper.user_id == user.id, Paper.sha256 == digest))
    if existing and existing.status != "failed":
        raise ConflictError("You have already uploaded this paper.")
    if existing:  # a failed attempt can be retried by uploading again
        _remove(session, container, existing)

    paper = Paper(id=new_id(), user_id=user.id, filename=name, sha256=digest, title=name[:-4])
    path = pdf_path(settings, paper.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    session.add(paper)
    try:
        session.commit()
    except IntegrityError:  # two identical uploads at the same moment
        session.rollback()
        path.unlink(missing_ok=True)
        raise ConflictError("You have already uploaded this paper.")
    background.add_task(
        process_paper, paper.id, container.db, settings, container.embedder, container.store
    )
    return paper


@router.get("", response_model=PaperPage)
def list_papers(
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    q: str = Query("", max_length=100),
    status: Literal["processing", "ready", "failed"] | None = None,
    sort: Literal["created_at", "title", "year"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    filters = [Paper.user_id == user.id]
    if q:
        filters.append(Paper.title.icontains(q, autoescape=True))
    if status:
        filters.append(Paper.status == status)
    column = getattr(Paper, sort)  # safe: `sort` is limited to three allowed names
    ordering = column.asc() if order == "asc" else column.desc()
    total = session.scalar(select(func.count()).select_from(Paper).where(*filters))
    items = session.scalars(
        select(Paper).where(*filters).order_by(ordering, Paper.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return PaperPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/stats")
def stats(user: User = Depends(current_user), session: Session = Depends(get_session)):
    mine = Paper.user_id == user.id
    by_status = dict(session.execute(select(Paper.status, func.count()).where(mine).group_by(Paper.status)).all())
    by_year = session.execute(
        select(Paper.year, func.count()).where(mine, Paper.status == "ready")
        .group_by(Paper.year).order_by(Paper.year)
    ).all()
    sections = session.execute(
        select(Chunk.section, func.count()).join(Paper).where(mine)
        .group_by(Chunk.section).order_by(func.count().desc()).limit(8)
    ).all()
    analyses = session.scalar(select(func.count()).select_from(Analysis).where(Analysis.user_id == user.id))
    pages = session.scalar(select(func.coalesce(func.sum(Paper.page_count), 0)).where(mine))
    return {
        "papers": sum(by_status.values()),
        "ready": by_status.get("ready", 0),
        "pages": pages,
        "analyses": analyses,
        "by_year": [{"year": str(y or "Unknown"), "count": c} for y, c in by_year],
        "by_section": [{"section": s, "count": c} for s, c in sections],
    }


@router.get("/{paper_id}", response_model=PaperOut)
def get_paper(paper_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    return owned_paper(session, user, paper_id)


@router.patch("/{paper_id}", response_model=PaperOut)
def update_paper(
    paper_id: str,
    body: PaperUpdate,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    """Automatic metadata can be wrong, so the user may correct it."""
    paper = owned_paper(session, user, paper_id)
    if paper.status == "processing":
        raise ConflictError("Wait until processing finishes.")
    paper.title, paper.authors, paper.year = body.title, body.authors, body.year
    _forget_analyses(session, user.id, paper.id)  # saved reports quote the old title
    session.commit()
    return paper


@router.get("/{paper_id}/chunks", response_model=list[ChunkOut])
def get_chunks(
    paper_id: str,
    page: int | None = Query(None, ge=1),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    owned_paper(session, user, paper_id)
    query = select(Chunk).where(Chunk.paper_id == paper_id)
    if page:
        query = query.where(Chunk.page == page)
    return session.scalars(query.order_by(Chunk.ordinal).offset(offset).limit(limit)).all()


def _forget_analyses(session: Session, user_id: str, paper_id: str) -> None:
    for analysis in session.scalars(select(Analysis).where(Analysis.user_id == user_id)):
        if paper_id in analysis.paper_ids:
            session.delete(analysis)


def _remove(session: Session, container: Container, paper: Paper) -> None:
    container.store.delete_paper(paper.user_id, paper.id)
    _forget_analyses(session, paper.user_id, paper.id)
    paper_id = paper.id
    session.delete(paper)
    session.commit()
    pdf_path(container.settings, paper_id).unlink(missing_ok=True)
    json_path(container.settings, paper_id).unlink(missing_ok=True)


@router.delete("/{paper_id}", status_code=204)
def delete_paper(
    paper_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    paper = owned_paper(session, user, paper_id)
    if paper.status == "processing":
        raise ConflictError("Wait until processing finishes before deleting.")
    _remove(session, container, paper)
    return Response(status_code=204)
