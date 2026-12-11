"""Semantic search: question -> vector -> closest chunks, with their paper and page."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Chunk, Paper
from app.services.embedding import Embedder
from app.services.grounding import Evidence
from app.services.vector_store import VectorStore


def to_evidence(rows: list[tuple[Chunk, Paper]], scores: dict[str, float] | None = None) -> list[Evidence]:
    return [
        Evidence(
            key=f"E{number}",
            chunk_id=chunk.id,
            paper_id=paper.id,
            paper_title=paper.title,
            page=chunk.page,
            section=chunk.section,
            text=chunk.text,
            score=(scores or {}).get(chunk.id),
        )
        for number, (chunk, paper) in enumerate(rows, start=1)
    ]


class Retriever:
    def __init__(self, embedder: Embedder, store: VectorStore):
        self.embedder = embedder
        self.store = store

    def search(
        self,
        session: Session,
        user_id: str,
        query: str,
        paper_ids: list[str] | None,
        limit: int,
        min_score: float = 0.0,
    ) -> list[Evidence]:
        hits = self.store.search(self.embedder.embed_query(query), user_id, paper_ids, limit)
        scores = {chunk_id: score for chunk_id, score in hits if score >= min_score}
        if not scores:
            return []
        # The SQL database is the source of truth; ownership is checked again here.
        rows = session.execute(
            select(Chunk, Paper)
            .join(Paper, Chunk.paper_id == Paper.id)
            .where(Chunk.id.in_(scores), Paper.user_id == user_id, Paper.status == "ready")
        ).all()
        rows = sorted(rows, key=lambda r: scores[r[0].id], reverse=True)
        return to_evidence([(r[0], r[1]) for r in rows], scores)
