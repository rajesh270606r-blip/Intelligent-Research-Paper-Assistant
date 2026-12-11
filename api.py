"""Shapes of requests and responses. Pydantic rejects bad input before our code runs."""
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
PaperId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f-]{36}$")]


def _reject_nul(value):
    items = value if isinstance(value, list) else [value]
    if any(isinstance(item, str) and "\x00" in item for item in items):
        raise ValueError("Text must not contain NUL characters.")
    return value


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    _no_nul = field_validator("*")(_reject_nul)


class RegisterRequest(Strict):
    email: Email
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(Strict):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str


class TokenOut(BaseModel):
    token: str
    user: UserOut


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    filename: str
    status: str
    error: str | None
    title: str
    authors: list[str]
    year: int | None
    doi: str | None
    abstract: str
    page_count: int
    char_count: int
    sections: list[str]
    created_at: datetime


class PaperPage(BaseModel):
    items: list[PaperOut]
    total: int
    page: int
    page_size: int


class PaperUpdate(Strict):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    authors: list[Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]] = Field(
        max_length=50
    )
    year: int | None = Field(default=None, ge=1800, le=2100)


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ordinal: int
    page: int
    section: str
    text: str


class AskRequest(Strict):
    question: Question
    paper_ids: list[PaperId] = Field(default_factory=list, max_length=20)


class SearchRequest(AskRequest):
    limit: int = Field(default=8, ge=1, le=30)


class SummaryRequest(Strict):
    paper_id: PaperId
    refresh: bool = False


class ComparisonRequest(Strict):
    paper_ids: list[PaperId] = Field(min_length=2, max_length=5)
    refresh: bool = False


class GapRequest(Strict):
    paper_ids: list[PaperId] = Field(min_length=1, max_length=8)
    refresh: bool = False


class AnalysisOut(BaseModel):
    id: str
    kind: str
    paper_ids: list[str]
    created_at: datetime
    result: dict
    cached: bool = False


class AnalysisListItem(BaseModel):
    id: str
    kind: str
    titles: list[str]
    created_at: datetime
