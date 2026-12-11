"""Turn a saved analysis into a Markdown report with page citations."""
import re

NOT_FOUND = "_Not found in the analysed passages._"


def _safe(text: str) -> str:
    """Stop document text from becoming active Markdown or HTML."""
    text = " ".join(str(text).split())
    return re.sub(r"([\\`*_\[\]<>|!])", r"\\\1", text)


def _label(key: str) -> str:
    return key.replace("_", " ").capitalize()


def _claims(claims: list[dict]) -> list[str]:
    if not claims:
        return [NOT_FOUND, ""]
    lines = []
    for claim in claims:
        refs = "; ".join(
            dict.fromkeys(f"{_safe(c['paper_title'])}, p. {c['page']}" for c in claim["citations"])
        )
        lines.append(f"- {_safe(claim['text'])} ({refs})")
        lines += [f"  > p. {c['page']}: \"{_safe(c['quote'])}\"" for c in claim["citations"]]
    return lines + [""]


def to_markdown(kind: str, result: dict) -> str:
    if kind == "summary":
        lines = [f"# Summary: {_safe(result['title'])}", ""]
        for name, claims in result["sections"].items():
            lines += [f"## {_label(name)}", *_claims(claims)]
    elif kind == "comparison":
        lines = ["# Multi-paper comparison", ""]
        lines += [f"{i}. {_safe(p['title'])}" for i, p in enumerate(result["papers"], 1)] + [""]
        for row in result["table"]:
            lines += [f"## {_label(row['aspect'])}"]
            for paper, claims in zip(result["papers"], row["cells"]):
                lines += [f"### {_safe(paper['title'])}", *_claims(claims)]
        lines += ["## Similarities", *_claims(result["similarities"])]
        lines += ["## Differences", *_claims(result["differences"])]
    else:
        lines = ["# Candidate research gaps", "", f"> {result['caveat']}", ""]
        for gap in result["gaps"]:
            lines += [
                f"## {_safe(gap['title'])}",
                f"_{gap['support']}; based on {', '.join(gap['limitation_ids'])}_",
                "",
                "**AI-written hypothesis:** " + _safe(gap["description"]),
                "",
                "**Research questions (AI suggestions)**",
                *[f"- {_safe(q)}" for q in gap["research_questions"]],
                "",
                "**Directions (AI suggestions)**",
                *[f"- {_safe(d)}" for d in gap["suggested_directions"]],
                "",
            ]
        if not result["gaps"]:
            lines += [result["message"], ""]
        lines += ["## Supporting limitations"]
        for item in result["limitations"]:
            lines += [f"### {item['id']} ({_label(item['category'])})", *_claims([item])]
    lines += ["", f"_Unsupported AI claims removed by verification: {result['rejected_claims']}_"]
    return "\n".join(lines)
