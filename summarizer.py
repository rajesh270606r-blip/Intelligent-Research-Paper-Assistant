"""Structured summary of one paper, every point tied to evidence."""
from app.database.models import Paper
from app.schemas.llm import SummaryOutput
from app.services.gemini_service import GeminiService
from app.services.grounding import format_evidence, verify_claims
from app.services.retriever import to_evidence

FIELDS = tuple(SummaryOutput.model_fields)

# When a paper is too long, these sections are kept first.
PRIORITY = [
    "Abstract",
    "Limitations",
    "Conclusion",
    "Future Work",
    "Results",
    "Discussion",
    "Evaluation",
    "Experiments",
    "Methodology",
    "Dataset",
    "Introduction",
]


def select_chunks(paper: Paper, max_chars: int) -> list:
    """Use the whole paper if it fits; otherwise the most informative sections."""
    chunks = list(paper.chunks)
    if sum(len(c.text) for c in chunks) <= max_chars:
        return chunks
    rank = {name: i for i, name in enumerate(PRIORITY)}
    chosen, used = [], 0
    for chunk in sorted(chunks, key=lambda c: (rank.get(c.section, len(rank)), c.ordinal)):
        if used + len(chunk.text) <= max_chars:
            chosen.append(chunk)
            used += len(chunk.text)
    return sorted(chosen, key=lambda c: c.ordinal)


def summarize(paper: Paper, llm: GeminiService, max_chars: int) -> dict:
    chunks = select_chunks(paper, max_chars)
    evidence = to_evidence([(c, paper) for c in chunks])
    prompt = (
        f"{format_evidence(evidence)}\n\n"
        "Summarise this paper. Fill each field with short claims (at most 5 per field). "
        "Leave a field empty if the passages say nothing about it."
    )
    output = llm.generate(prompt, SummaryOutput)
    sections, rejected = {}, 0
    for name in FIELDS:
        sections[name], dropped = verify_claims(getattr(output, name), evidence)
        rejected += dropped
    return {
        "paper_id": paper.id,
        "title": paper.title,
        "sections": sections,
        "rejected_claims": rejected,
        "passages_used": len(chunks),
        "passages_total": len(paper.chunks),
    }
