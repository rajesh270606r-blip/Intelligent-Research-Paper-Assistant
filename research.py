"""Search, question answering, summaries, comparison, gaps and reports."""
import hashlib
import json
from typing import Callable, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import Analysis, Paper, User, utcnow
from app.dependencies import (
    Container,
    ai_user,
    current_user,
    get_container,
    get_session,
    owned_paper,
    ready_papers,
)
from app.errors import NotFoundError
from app.schemas.api import (
    AnalysisListItem,
    AnalysisOut,
    AskRequest,
    ComparisonRequest,
    GapRequest,
    SearchRequest,
    SummaryRequest,
)
from app.services.comparison import compare
from app.services.gap_identifier import identify_gaps
from app.services.report import to_markdown
from app.services.summarizer import summarize

router = APIRouter(tags=["research"])

PROMPT_VERSION = "1"  # change this when prompts change, so old cached results are not reused


def _check_selection(session: Session, user: User, paper_ids: list[str]) -> list[str] | None:
    if not paper_ids:
        return None  # search the whole library
    return [p.id for p in ready_papers(session, user, paper_ids)]


@router.post("/search")
def search(
    body: SearchRequest,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    ids = _check_selection(session, user, body.paper_ids)
    hits = container.retriever.search(session, user.id, body.question, ids, body.limit)
    return {"results": container.rag._describe(hits)}


@router.post("/chat")
def chat(
    body: AskRequest,
    user: User = Depends(ai_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    ids = _check_selection(session, user, body.paper_ids)
    return container.rag.answer(session, user.id, body.question, ids)


def _cache_key(kind: str, paper_ids: list[str], container: Container) -> str:
    raw = json.dumps(
        [kind, sorted(paper_ids), container.llm.model, PROMPT_VERSION,
         container.settings.max_context_chars]
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def _cached_analysis(
    session: Session,
    container: Container,
    user: User,
    kind: str,
    paper_ids: list[str],
    refresh: bool,
    build: Callable[[], dict],
) -> AnalysisOut:
    """Return a saved result if we have one, otherwise build and save it."""
    key = _cache_key(kind, paper_ids, container)
    query = select(Analysis).where(Analysis.user_id == user.id, Analysis.cache_key == key)
    row = session.scalar(query)
    cached = row is not None and not refresh
    if not cached:
        result = build()
        row = session.scalar(query)
        if row is None:
            row = Analysis(user_id=user.id, kind=kind, cache_key=key, paper_ids=paper_ids, result=result)
            session.add(row)
        else:
            row.result, row.paper_ids, row.created_at = result, paper_ids, utcnow()
        try:
            session.commit()
        except IntegrityError:  # another request saved the same result first
            session.rollback()
            row = session.scalar(query)
    return AnalysisOut(
        id=row.id, kind=row.kind, paper_ids=row.paper_ids, created_at=row.created_at,
        result=row.result, cached=cached,
    )


def _summary(session, container, user, paper: Paper, refresh: bool = False) -> AnalysisOut:
    return _cached_analysis(
        session, container, user, "summary", [paper.id], refresh,
        lambda: summarize(paper, container.llm, container.settings.max_context_chars),
    )


@router.post("/analyses/summary", response_model=AnalysisOut)
def create_summary(
    body: SummaryRequest,
    user: User = Depends(ai_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    paper = ready_papers(session, user, [body.paper_id])[0]
    return _summary(session, container, user, paper, body.refresh)


@router.post("/analyses/comparison", response_model=AnalysisOut)
def create_comparison(
    body: ComparisonRequest,
    user: User = Depends(ai_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    papers = ready_papers(session, user, body.paper_ids)
    if len(papers) < 2:
        raise NotFoundError("Choose at least two different papers.")

    def build() -> dict:
        summaries = [_summary(session, container, user, p).result for p in papers]
        return compare(summaries, container.llm)

    return _cached_analysis(
        session, container, user, "comparison", [p.id for p in papers], body.refresh, build
    )


@router.post("/analyses/gaps", response_model=AnalysisOut)
def create_gaps(
    body: GapRequest,
    user: User = Depends(ai_user),
    session: Session = Depends(get_session),
    container: Container = Depends(get_container),
):
    papers = ready_papers(session, user, body.paper_ids)
    return _cached_analysis(
        session, container, user, "gaps", [p.id for p in papers], body.refresh,
        lambda: identify_gaps(
            papers, container.llm, container.embedder, container.settings.max_context_chars
        ),
    )


@router.get("/analyses", response_model=list[AnalysisListItem])
def list_analyses(
    kind: Literal["summary", "comparison", "gaps"] | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    query = select(Analysis).where(Analysis.user_id == user.id)
    if kind:
        query = query.where(Analysis.kind == kind)
    rows = session.scalars(query.order_by(Analysis.created_at.desc()).offset(offset).limit(limit)).all()
    ids = {pid for row in rows for pid in row.paper_ids}
    titles = dict(
        session.execute(select(Paper.id, Paper.title).where(Paper.user_id == user.id, Paper.id.in_(ids))).all()
    )
    return [
        AnalysisListItem(
            id=r.id, kind=r.kind, created_at=r.created_at,
            titles=[titles.get(pid, "Deleted paper") for pid in r.paper_ids],
        )
        for r in rows
    ]


def _owned_analysis(session: Session, user: User, analysis_id: str) -> Analysis:
    row = session.scalar(
        select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user.id)
    )
    if row is None:
        raise NotFoundError("Report not found.")
    return row


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(
    analysis_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    row = _owned_analysis(session, user, analysis_id)
    return AnalysisOut(
        id=row.id, kind=row.kind, paper_ids=row.paper_ids, created_at=row.created_at,
        result=row.result, cached=True,
    )


@router.get("/analyses/{analysis_id}/report")
def download_report(
    analysis_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    row = _owned_analysis(session, user, analysis_id)
    return Response(
        to_markdown(row.kind, row.result),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{row.kind}-report.md"'},
    )
