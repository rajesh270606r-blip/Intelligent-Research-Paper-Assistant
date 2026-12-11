"""The anti-hallucination gate.

The AI must attach a word-for-word quote to every claim. This module checks, in plain
Python, that (1) the cited passage was really supplied, (2) the quote really is in it and
(3) every number in the claim appears in a cited passage. Claims that fail are removed.

Limit: this proves the evidence exists, not that the AI interpreted it correctly.
Readers should still open the cited page for anything important.
"""
import re
import unicodedata
from dataclasses import dataclass

from app.schemas.llm import Claim

MIN_QUOTE_CHARS = 20


@dataclass
class Evidence:
    key: str
    chunk_id: str
    paper_id: str
    paper_title: str
    page: int
    section: str
    text: str
    score: float | None = None


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return " ".join(re.findall(r"[^\W_]+", text))


def _numbers(text: str) -> set[str]:
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 12,000 -> 12000
    return set(re.findall(r"\d+(?:\.\d+)?", cleaned))


def numbers_supported(claim: str, passages: list[str]) -> bool:
    available = set().union(*(_numbers(p) for p in passages)) if passages else set()
    return _numbers(claim) <= available


def format_evidence(evidence: list[Evidence]) -> str:
    """Text block shown to the AI. Angle brackets are neutralised so a PDF cannot fake tags."""
    blocks = []
    for item in evidence:
        safe = item.text.replace("<", "‹").replace(">", "›")
        title = item.paper_title.replace("<", "‹").replace(">", "›").replace('"', "'")
        blocks.append(
            f'<passage id="{item.key}" paper="{title}" page="{item.page}">\n{safe}\n</passage>'
        )
    return "\n".join(blocks)


def verify_claim(claim: Claim, by_key: dict[str, Evidence]) -> dict | None:
    """Return the claim with its verified citations, or None if it is unsupported."""
    citations = []
    seen: set[tuple[str, str]] = set()
    for citation in claim.citations:
        item = by_key.get(citation.evidence_id.strip().strip("[]"))
        quote = _normalise(citation.quote.replace("‹", "<").replace("›", ">"))
        if item is None or len(quote) < MIN_QUOTE_CHARS or (item.key, quote) in seen:
            continue
        if f" {quote} " not in f" {_normalise(item.text)} ":
            continue
        seen.add((item.key, quote))
        citations.append(
            {
                "paper_id": item.paper_id,
                "paper_title": item.paper_title,
                "page": item.page,
                "section": item.section,
                "chunk_id": item.chunk_id,
                "quote": citation.quote.strip(),
            }
        )
    if not citations or not claim.text.strip():
        return None
    cited_ids = {c["chunk_id"] for c in citations}
    # A paper's own title may contain numbers (e.g. "YOLOv8"), so titles count as support too.
    passages = [f"{e.paper_title}\n{e.text}" for e in by_key.values() if e.chunk_id in cited_ids]
    if not numbers_supported(claim.text, passages):
        return None
    return {"text": claim.text.strip(), "citations": citations}


def verify_claims(claims: list[Claim], evidence: list[Evidence]) -> tuple[list[dict], int]:
    """Return (verified claims, number of claims rejected)."""
    by_key = {e.key: e for e in evidence}
    verified = [v for v in (verify_claim(c, by_key) for c in claims) if v]
    return verified, len(claims) - len(verified)
