"""Tidy raw PDF text without changing its meaning."""
import re
import unicodedata
from collections import Counter


def clean_text(text: str) -> str:
    """Normalise characters, join words split by hyphens, and remove extra spaces/blank lines."""
    text = unicodedata.normalize("NFKC", text)  # e.g. the single "fi" ligature -> "f" + "i"
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f­]", "", text)
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text)  # "classi-\nfication" -> "classification"
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def remove_repeated_lines(pages: list[str]) -> list[str]:
    """Remove running headers/footers: a short first or last line repeated on most pages."""
    if len(pages) < 3:
        return pages

    def signature(line: str) -> str:
        return re.sub(r"\d+", "#", line.strip().lower())

    def edge_indexes(lines: list[str]) -> set[int]:
        filled = [i for i, line in enumerate(lines) if line.strip()]
        return set(filled[:1] + filled[-1:])  # only the very first and last line

    counts: Counter[str] = Counter()
    for page in pages:
        lines = page.split("\n")
        counts.update({signature(lines[i]) for i in edge_indexes(lines) if len(lines[i]) <= 120})

    threshold = max(3, int(len(pages) * 0.6))
    repeated = {sig for sig, count in counts.items() if count >= threshold}

    cleaned = []
    for page in pages:
        lines = page.split("\n")
        edges = edge_indexes(lines)
        kept = [l for i, l in enumerate(lines) if not (i in edges and signature(l) in repeated)]
        cleaned.append("\n".join(kept).strip())
    return cleaned
