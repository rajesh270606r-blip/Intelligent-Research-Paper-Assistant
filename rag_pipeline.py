"""RAG = Retrieval-Augmented Generation: find evidence first, then let the AI answer from it."""
from sqlalchemy.orm import Session

from app.config import Settings
from app.schemas.llm import AnswerOutput
from app.services.gemini_service import GeminiService
from app.services.grounding import Evidence, format_evidence, verify_claims
from app.services.retriever import Retriever

INSUFFICIENT = "The uploaded papers do not contain enough evidence to answer this question."


class RagPipeline:
    def __init__(self, retriever: Retriever, llm: GeminiService, settings: Settings):
        self.retriever = retriever
        self.llm = llm
        self.settings = settings

    def answer(
        self, session: Session, user_id: str, question: str, paper_ids: list[str] | None
    ) -> dict:
        evidence = self.retriever.search(
            session, user_id, question, paper_ids, self.settings.top_k, self.settings.min_score
        )
        if not evidence:
            return self._insufficient([], 0)
        prompt = (
            f"{format_evidence(evidence)}\n\n"
            f"Question: {question}\n\n"
            "Answer as short factual statements, each with citations. If the passages cannot "
            "answer the question, set sufficient_evidence to false and return no statements."
        )
        output = self.llm.generate(prompt, AnswerOutput)
        statements, rejected = verify_claims(output.statements, evidence)
        if not output.sufficient_evidence or not statements:
            return self._insufficient(evidence, rejected)
        return {
            "sufficient_evidence": True,
            "message": "",
            "statements": statements,
            "rejected_claims": rejected,
            "retrieved": self._describe(evidence),
        }

    def _insufficient(self, evidence: list[Evidence], rejected: int) -> dict:
        return {
            "sufficient_evidence": False,
            "message": INSUFFICIENT,
            "statements": [],
            "rejected_claims": rejected,
            "retrieved": self._describe(evidence),
        }

    @staticmethod
    def _describe(evidence: list[Evidence]) -> list[dict]:
        return [
            {
                "paper_id": e.paper_id,
                "paper_title": e.paper_title,
                "page": e.page,
                "section": e.section,
                "score": e.score,
                "text": e.text,
            }
            for e in evidence
        ]
