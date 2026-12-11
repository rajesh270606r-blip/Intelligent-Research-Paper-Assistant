"""Shared test setup. No internet, no API key: Gemini is replaced by a fake."""
import os
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "scripts")]

from make_sample_pdfs import PAPERS, build  # noqa: E402

from app.config import Settings  # noqa: E402
from app.database.session import Base, Database  # noqa: E402
from app.main import build_container, create_app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402
from app.schemas import llm as shapes  # noqa: E402


class FakeLLM:
    """Quotes the first passage of each paper, plus one made-up claim that must be rejected."""

    model = "fake-model"
    configured = True

    def __init__(self):
        self.calls: list[str] = []

    @staticmethod
    def _passages(prompt: str) -> list[tuple[str, str, str]]:
        return re.findall(r'<passage id="(E\d+)" paper="([^"]*)" page="\d+">\n(.*?)\n</passage>', prompt, re.S)

    def _claims(self, prompt: str, papers: int = 1) -> list[shapes.Claim]:
        firsts: dict[str, tuple[str, str]] = {}
        for key, paper, text in self._passages(prompt):
            firsts.setdefault(paper, (key, " ".join(text.split()[:10])))
        chosen = list(firsts.values())[:papers]
        good = shapes.Claim(
            text="The paper describes its study.",
            citations=[shapes.Citation(evidence_id=k, quote=q) for k, q in chosen],
        )
        fake = shapes.Claim(
            text="It reaches 99.99 percent accuracy.",
            citations=[shapes.Citation(evidence_id="E999", quote="this quote does not exist at all")],
        )
        return [good, fake]

    def generate(self, prompt, schema):
        self.calls.append(schema.__name__)
        if schema is shapes.AnswerOutput:
            return shapes.AnswerOutput(sufficient_evidence=True, statements=self._claims(prompt))
        if schema is shapes.SummaryOutput:
            return shapes.SummaryOutput(**{f: self._claims(prompt) for f in schema.model_fields})
        if schema is shapes.ComparisonOutput:
            return shapes.ComparisonOutput(similarities=self._claims(prompt, 2), differences=[])
        if schema is shapes.LimitationsOutput:
            return shapes.LimitationsOutput(
                limitations=[
                    shapes.Limitation(text=c.text, category="data", stated_by_authors=True, citations=c.citations)
                    for c in self._claims(prompt)
                ]
            )
        return shapes.GapsOutput(
            gaps=[
                shapes.CandidateGap(
                    title="Field validation", description="Evaluate outside the lab.",
                    limitation_ids=["L1", "L2", "L999"], research_questions=["Does it transfer?"],
                    suggested_directions=["Collect field data."],
                ),
                shapes.CandidateGap(
                    title="Unsupported", description="No basis.", limitation_ids=["L999"],
                    research_questions=[], suggested_directions=[],
                ),
            ]
        )


# Set TEST_DATABASE_URL to run the same tests on an EMPTY, disposable PostgreSQL database.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


def _wipe(url: str) -> None:
    engine = Database(url).engine
    with engine.begin() as connection:
        Base.metadata.drop_all(connection)
        connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    engine.dispose()


@pytest.fixture
def settings(tmp_path):
    if TEST_DATABASE_URL:
        _wipe(TEST_DATABASE_URL)
    return Settings(
        _env_file=None,
        gemini_api_key="",
        embedding_provider="hashing",
        database_url=TEST_DATABASE_URL or f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        qdrant_url="",
        qdrant_path=tmp_path / "qdrant",
        upload_dir=tmp_path / "uploads",
        output_dir=tmp_path / "outputs",
        min_score=0.0,
        allowed_hosts="testserver",
        max_upload_mb=2,
    )


@pytest.fixture
def sample_pdfs(tmp_path):
    paths = []
    for name, paper in PAPERS.items():
        build(tmp_path / name, paper)
        paths.append(tmp_path / name)
    return paths


@pytest.fixture
def client(settings):
    limiter.reset()
    container = build_container(settings)
    fake = FakeLLM()
    container.llm = container.rag.llm = fake
    with TestClient(create_app(settings, container)) as test_client:
        test_client.fake = fake
        yield test_client


def register(client, email="student@example.com") -> dict:
    response = client.post("/api/v1/auth/register", json={"email": email, "password": "long-test-password"})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def upload(client, headers, path) -> dict:
    with path.open("rb") as handle:
        response = client.post("/api/v1/papers", headers=headers, files={"file": (path.name, handle, "application/pdf")})
    assert response.status_code == 202, response.text
    return client.get(f"/api/v1/papers/{response.json()['id']}", headers=headers).json()
