"""Compare papers: a side-by-side table plus cross-paper similarities and differences."""
from app.schemas.llm import ComparisonOutput
from app.services.gemini_service import GeminiService
from app.services.grounding import Evidence, format_evidence, verify_claims

ASPECTS = ("objective", "methodology", "datasets", "evaluation_metrics", "key_results", "limitations")


def _evidence_from_summaries(summaries: list[dict]) -> list[Evidence]:
    """Reuse only the quotes that already passed verification."""
    quotes: dict[str, dict] = {}
    for summary in summaries:
        for aspect in ASPECTS:
            for claim in summary["sections"][aspect]:
                for c in claim["citations"]:
                    entry = quotes.setdefault(c["chunk_id"], {**c, "quotes": []})
                    if c["quote"] not in entry["quotes"]:
                        entry["quotes"].append(c["quote"])
    return [
        Evidence(
            key=f"E{i}",
            chunk_id=chunk_id,
            paper_id=q["paper_id"],
            paper_title=q["paper_title"],
            page=q["page"],
            section=q["section"],
            text="\n".join(q["quotes"]),
        )
        for i, (chunk_id, q) in enumerate(quotes.items(), start=1)
    ]


def _across_papers(claims: list[dict]) -> list[dict]:
    """A similarity or difference must cite at least two different papers."""
    return [c for c in claims if len({x["paper_id"] for x in c["citations"]}) >= 2]


def compare(summaries: list[dict], llm: GeminiService) -> dict:
    table = [
        {"aspect": aspect, "cells": [s["sections"][aspect] for s in summaries]}
        for aspect in ASPECTS
    ]
    evidence = _evidence_from_summaries(summaries)
    similarities, differences, rejected = [], [], 0
    if len({e.paper_id for e in evidence}) >= 2:
        prompt = (
            f"{format_evidence(evidence)}\n\n"
            "These passages come from different papers. List important similarities and "
            "differences (at most 6 each). Each claim must cite passages from at least two "
            "different papers. Refer to papers by their titles."
        )
        output = llm.generate(prompt, ComparisonOutput)
        sim, _ = verify_claims(output.similarities, evidence)
        diff, _ = verify_claims(output.differences, evidence)
        similarities, differences = _across_papers(sim), _across_papers(diff)
        rejected = (
            len(output.similarities) + len(output.differences) - len(similarities) - len(differences)
        )
    return {
        "papers": [{"paper_id": s["paper_id"], "title": s["title"]} for s in summaries],
        "table": table,
        "similarities": similarities,
        "differences": differences,
        "rejected_claims": rejected,
    }
