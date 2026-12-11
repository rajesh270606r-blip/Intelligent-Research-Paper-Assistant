"""Find research-paper section headings and tag each piece of text with its section."""
import re
from dataclasses import dataclass

KNOWN_SECTIONS = {
    "abstract": "Abstract",
    "introduction": "Introduction",
    "related work": "Related Work",
    "related works": "Related Work",
    "literature review": "Related Work",
    "background": "Background",
    "method": "Methodology",
    "methods": "Methodology",
    "methodology": "Methodology",
    "materials and methods": "Methodology",
    "proposed method": "Methodology",
    "proposed approach": "Methodology",
    "approach": "Methodology",
    "dataset": "Dataset",
    "datasets": "Dataset",
    "data": "Dataset",
    "experiments": "Experiments",
    "experimental setup": "Experiments",
    "experimental results": "Results",
    "evaluation": "Evaluation",
    "results": "Results",
    "results and discussion": "Results",
    "discussion": "Discussion",
    "limitations": "Limitations",
    "limitations and future work": "Limitations",
    "threats to validity": "Limitations",
    "future work": "Future Work",
    "conclusion": "Conclusion",
    "conclusions": "Conclusion",
    "conclusion and future work": "Conclusion",
    "acknowledgments": "Acknowledgments",
    "acknowledgements": "Acknowledgments",
    "references": "References",
    "bibliography": "References",
    "appendix": "Appendix",
}

_NUMBERING = r"(?:(?:\d{1,2}(?:\.\d{1,2}){0,2}|[IVX]{1,5})[.)]?\s+)?"
_HEADING = re.compile(rf"^{_NUMBERING}(?P<name>[A-Za-z][A-Za-z &-]{{2,60}}?)\s*[:.]?$")
_INLINE_ABSTRACT = re.compile(r"^abstract\s*[:.—–-]\s*(?P<rest>\S.*)$", re.IGNORECASE)
_CUSTOM = re.compile(r"^\d{1,2}\.\s+(?P<name>[A-Z][A-Za-z-]+(?:\s+[A-Za-z-]+){0,6})$")


@dataclass
class Segment:
    page: int
    section: str
    text: str


def detect_heading(line: str, current: str = "") -> str | None:
    line = line.strip()
    if not line or len(line) > 70:
        return None
    match = _HEADING.match(line)
    if match:
        known = KNOWN_SECTIONS.get(match["name"].strip().lower())
        # A real heading starts with a capital; this skips sentences wrapped mid-line.
        if known and match["name"][0].isupper():
            return known
    if current == "References":  # numbered reference entries are not headings
        return None
    custom = _CUSTOM.match(line)
    return custom["name"] if custom else None


def identify_sections(pages: list[tuple[int, str]]) -> list[Segment]:
    """Split (page_number, text) pairs into segments that each have one page and one section."""
    current = "Front Matter"
    segments: list[Segment] = []
    for page_number, text in pages:
        buffer: list[str] = []

        def flush() -> None:
            body = "\n".join(buffer).strip()
            if body:
                segments.append(Segment(page_number, current, body))
            buffer.clear()

        for line in text.split("\n"):
            inline = _INLINE_ABSTRACT.match(line.strip())
            if inline:
                flush()
                current = "Abstract"
                buffer.append(inline["rest"])
                continue
            heading = detect_heading(line, current)
            if heading:
                flush()
                current = heading
                continue
            buffer.append(line)
        flush()
    return segments


def section_names(segments: list[Segment]) -> list[str]:
    return list(dict.fromkeys(s.section for s in segments))
