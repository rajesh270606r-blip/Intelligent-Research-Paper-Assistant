"""Cut text into small overlapping pieces ("chunks") for search.

A chunk never crosses a page or section boundary, so every citation has one exact page.
"""
import re
from dataclasses import dataclass

from app.services.section_identifier import Segment

SKIPPED_SECTIONS = {"References", "Acknowledgments"}


@dataclass
class TextChunk:
    ordinal: int
    page: int
    section: str
    text: str


def _split_words(words: list[str], size: int, overlap: int) -> list[str]:
    pieces, start = [], 0
    while start < len(words):
        end = min(start + size, len(words))
        if end < len(words):
            # Prefer to end at a sentence boundary in the last third of the window.
            for position in range(end, start + (size * 2) // 3, -1):
                if re.search(r"[.!?]$", words[position - 1]):
                    end = position
                    break
        pieces.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(end - overlap, start + 1)
    return pieces


def chunk_segments(segments: list[Segment], size: int = 220, overlap: int = 40) -> list[TextChunk]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("chunk size must be positive and larger than the overlap")
    chunks: list[TextChunk] = []
    for segment in segments:
        if segment.section in SKIPPED_SECTIONS:
            continue
        for piece in _split_words(segment.text.split(), size, overlap):
            if len(piece) < 30:  # page numbers and other fragments
                continue
            chunks.append(TextChunk(len(chunks), segment.page, segment.section[:120], piece))
    return chunks
