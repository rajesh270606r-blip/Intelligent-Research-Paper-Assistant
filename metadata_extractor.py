"""Best-effort metadata. When unsure, a field is left empty rather than guessed."""
import re
from dataclasses import dataclass, field

from app.services.pdf_processor import ExtractedDocument
from app.services.section_identifier import Segment
from app.services.text_cleaner import clean_text

_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>]+", re.IGNORECASE)
_YEAR = re.compile(r"\b(19[89]\d|20\d{2})\b")
_BAD_TITLE = re.compile(r"^(untitled|microsoft word|.*\.(docx?|tex|dvi|pdf)$|arxiv:)", re.IGNORECASE)
_NAME = re.compile(r"^[A-Z][A-Za-z'.-]*(?:\s+[A-Z][A-Za-z'.-]*){1,3}$")
_NOT_NAMES = re.compile(r"university|institute|department|college|laboratory|journal|proceedings", re.I)


@dataclass
class PaperMetadata:
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    abstract: str = ""


def _title_from_layout(lines: list[dict]) -> str:
    candidates = [l for l in lines if len(l["text"]) > 3 and not _BAD_TITLE.match(l["text"])]
    if not candidates:
        return ""
    largest = max(l["size"] for l in candidates)
    return " ".join(l["text"] for l in candidates if l["size"] == largest)[:500]


def _split_authors(text: str) -> list[str]:
    parts = re.split(r",|;|\band\b|&", text)
    names = [re.sub(r"[\d*†‡]+", "", p).strip() for p in parts]
    return [n for n in names if _NAME.match(n) and not _NOT_NAMES.search(n)][:20]


def _authors_from_layout(lines: list[dict], title: str) -> list[str]:
    for index, line in enumerate(lines[:-1]):
        next_line = lines[index + 1]
        if line["text"] in title and next_line["text"] not in title:
            return _split_authors(next_line["text"])
    return []


def extract_metadata(document: ExtractedDocument, segments: list[Segment]) -> PaperMetadata:
    info = document.metadata
    title = clean_text(info.get("title") or "").replace("\n", " ")
    if len(title) < 8 or _BAD_TITLE.match(title):
        title = _title_from_layout(document.first_page_lines)
    title = title or document.filename.rsplit(".", 1)[0]

    authors = _split_authors(clean_text(info.get("author", ""))) or _authors_from_layout(
        document.first_page_lines, title
    )

    first_page = document.pages[0].text if document.pages else ""
    doi = _DOI.search(first_page)
    # Only trust a year printed near the top of page 1 (file creation dates are misleading).
    year = _YEAR.search("\n".join(first_page.split("\n")[:8]))

    abstract = " ".join(s.text.replace("\n", " ") for s in segments if s.section == "Abstract")
    return PaperMetadata(
        title=title[:500],
        authors=authors,
        year=int(year.group()) if year else None,
        doi=doi.group().rstrip(".,;)")[:200] if doi else None,
        abstract=abstract[:5000],
    )
