"""The exact JSON shapes Gemini must return. (No default values: Gemini rejects them.)"""
from typing import Literal

from pydantic import BaseModel

LimitationCategory = Literal[
    "data",
    "methodology",
    "evaluation",
    "generalizability",
    "computational",
    "reproducibility",
    "ethics_safety",
    "deployment",
    "other",
]


class Citation(BaseModel):
    evidence_id: str
    quote: str


class Claim(BaseModel):
    text: str
    citations: list[Citation]


class AnswerOutput(BaseModel):
    sufficient_evidence: bool
    statements: list[Claim]


class SummaryOutput(BaseModel):
    objective: list[Claim]
    methodology: list[Claim]
    datasets: list[Claim]
    evaluation_metrics: list[Claim]
    key_results: list[Claim]
    contributions: list[Claim]
    limitations: list[Claim]
    future_work: list[Claim]


class ComparisonOutput(BaseModel):
    similarities: list[Claim]
    differences: list[Claim]


class Limitation(BaseModel):
    text: str
    category: LimitationCategory
    stated_by_authors: bool
    citations: list[Citation]


class LimitationsOutput(BaseModel):
    limitations: list[Limitation]


class CandidateGap(BaseModel):
    title: str
    description: str
    limitation_ids: list[str]
    research_questions: list[str]
    suggested_directions: list[str]


class GapsOutput(BaseModel):
    gaps: list[CandidateGap]
