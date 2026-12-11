"""Qdrant: stores vectors and finds the nearest ones.

With QDRANT_URL empty, Qdrant runs inside this program and saves to a folder
(no Docker needed). With QDRANT_URL set, it talks to a Qdrant server.
"""
import hashlib
import threading
from contextlib import nullcontext

from qdrant_client import QdrantClient, models


class VectorStore:
    def __init__(self, embedding_name: str, url: str = "", path: str | None = None):
        if url:
            self.client = QdrantClient(url=url, timeout=30)
            self._lock = nullcontext()
        else:
            self.client = QdrantClient(path=path) if path else QdrantClient(":memory:")
            self._lock = threading.RLock()  # embedded mode is not thread-safe
        # One collection per embedding model: vectors from different models cannot be mixed.
        self.collection = "chunks_" + hashlib.sha256(embedding_name.encode()).hexdigest()[:12]

    def _ensure_collection(self, size: int) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE),
            )

    def upsert(self, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        if not ids:
            return
        points = [
            models.PointStruct(id=i, vector=v, payload=p) for i, v, p in zip(ids, vectors, payloads)
        ]
        with self._lock:
            self._ensure_collection(len(vectors[0]))
            for start in range(0, len(points), 128):
                self.client.upsert(self.collection, points=points[start : start + 128])

    @staticmethod
    def _filter(user_id: str, paper_ids: list[str] | None) -> models.Filter:
        must = [models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id))]
        if paper_ids:
            must.append(
                models.FieldCondition(key="paper_id", match=models.MatchAny(any=paper_ids))
            )
        return models.Filter(must=must)

    def search(
        self, vector: list[float], user_id: str, paper_ids: list[str] | None, limit: int
    ) -> list[tuple[str, float]]:
        """Return (chunk_id, score). The user filter keeps users' libraries separate."""
        with self._lock:
            if not self.client.collection_exists(self.collection):
                return []
            result = self.client.query_points(
                self.collection,
                query=vector,
                query_filter=self._filter(user_id, paper_ids),
                limit=limit,
            )
        return [(str(p.id), float(p.score)) for p in result.points]

    def delete_paper(self, user_id: str, paper_id: str) -> None:
        with self._lock:
            if self.client.collection_exists(self.collection):
                self.client.delete(
                    self.collection,
                    points_selector=models.FilterSelector(filter=self._filter(user_id, [paper_id])),
                )

    def ping(self) -> None:
        with self._lock:
            self.client.get_collections()

    def close(self) -> None:
        self.client.close()
