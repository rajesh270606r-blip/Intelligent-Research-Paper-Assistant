"""Turn text into vectors (lists of numbers). Similar meaning gives nearby vectors."""
import hashlib
import logging
import re
import threading
from typing import Protocol

import numpy as np

from app.config import Settings
from app.errors import EmbeddingError

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Runs on your own computer. The model downloads once on first use."""

    def __init__(self, model_name: str, query_prefix: str = ""):
        self.name = model_name
        self.query_prefix = query_prefix
        self._model = None
        self._lock = threading.Lock()

    def _encode(self, texts: list[str]) -> list[list[float]]:
        try:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer  # slow import

                    logger.info("Loading embedding model %s", self.name)
                    self._model = SentenceTransformer(self.name)
                vectors = self._model.encode(texts, normalize_embeddings=True, batch_size=32)
        except Exception as exc:
            logger.exception("Embedding failed")
            raise EmbeddingError(
                "Could not load or run the embedding model. The first run needs internet access."
            ) from exc
        return vectors.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([self.query_prefix + text])[0]


class GeminiEmbedder:
    """Uses a Gemini embedding model (set EMBEDDING_MODEL=gemini-embedding-001)."""

    def __init__(self, client_factory, model_name: str):
        self.name = model_name
        self._client_factory = client_factory

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        client = self._client_factory()
        vectors: list[list[float]] = []
        try:
            for start in range(0, len(texts), 50):
                response = client.models.embed_content(
                    model=self.name,
                    contents=texts[start : start + 50],
                    config=types.EmbedContentConfig(task_type=task_type),
                )
                vectors.extend(list(e.values) for e in response.embeddings)
        except Exception as exc:
            logger.exception("Gemini embedding failed")
            raise EmbeddingError("The Gemini embedding request failed (check key and quota).") from exc
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


class HashingEmbedder:
    """Word-matching only. For tests and offline demos, NOT for real research use."""

    name = "hashing-384"
    size = 384

    def _vector(self, text: str) -> list[float]:
        vector = np.zeros(self.size)
        for word in re.findall(r"[a-z0-9]{3,}", text.lower()):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4], "big") % self.size] += 1.0
        norm = np.linalg.norm(vector)
        if norm == 0:
            vector[0], norm = 1.0, 1.0
        return (vector / norm).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


def build_embedder(settings: Settings, client_factory) -> Embedder:
    if settings.embedding_provider == "hashing":
        return HashingEmbedder()
    if settings.embedding_provider == "gemini":
        return GeminiEmbedder(client_factory, settings.embedding_model)
    return SentenceTransformerEmbedder(settings.embedding_model, settings.embedding_query_prefix)
