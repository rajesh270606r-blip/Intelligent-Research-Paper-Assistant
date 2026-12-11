"""Extract text and metadata from a PDF, keeping every page number.

Run from the backend folder:
    python -m app.services.pdf_processor path\\to\\paper.pdf

Ordinary extraction reads only the text layer. It does NOT read pictures of text.
Scanned pages need OCR, which is optional (--ocr, requires Tesseract).
"""
import argparse
import json
import logging
import sys
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

from app.errors import (
    EmptyPDFError,
    EncryptedPDFError,
    InvalidPDFError,
    PDFError,
    PDFNotFoundError,
)
from app.services.text_cleaner import clean_text, remove_repeated_lines

logger = logging.getLogger(__name__)

MIN_CHARS_PER_PAGE = 50  # below this on average, the PDF is probably scanned images


@dataclass
class PageText:
    page_number: int  # starts at 1, same as a PDF viewer
    text: str
    char_count: int
    ocr_used: bool = False


@dataclass
class ExtractedDocument:
    filename: str
    total_pages: int
    total_characters: int
    metadata: dict
    pages: list[PageText]
    full_text: str
    is_probably_scanned: bool
    first_page_lines: list[dict] = field(default_factory=list)  # used to guess the title
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("first_page_lines")
        return data


def _first_page_lines(page: pymupdf.Page) -> list[dict]:
    """Lines on page 1 with their font size."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if spans:
                lines.append(
                    {
                        "text": " ".join(s["text"].strip() for s in spans),
                        "size": round(max(s["size"] for s in spans), 1),
                    }
                )
    return lines


def _ocr_page(page: pymupdf.Page, language: str) -> str:
    textpage = page.get_textpage_ocr(language=language, dpi=300, full=True)
    return page.get_text("text", textpage=textpage)


_PYMUPDF_LOCK = threading.Lock()  # PyMuPDF is not safe to use from several threads at once


def extract_pdf(path: str | Path, **options) -> ExtractedDocument:
    """Read a PDF and return its pages, metadata and counts (one PDF at a time)."""
    with _PYMUPDF_LOCK:
        return _extract(path, **options)


def _extract(
    path: str | Path, *, max_pages: int = 500, ocr: bool = False, ocr_language: str = "eng"
) -> ExtractedDocument:
    path = Path(path)
    if not path.is_file():
        raise PDFNotFoundError(f"File not found: {path.name}")
    if path.suffix.lower() != ".pdf":
        raise InvalidPDFError("Only files ending in .pdf are accepted.")
    if path.stat().st_size == 0:
        raise InvalidPDFError("The file is empty (0 bytes).")
    with path.open("rb") as handle:
        if b"%PDF-" not in handle.read(1024):
            raise InvalidPDFError("The file content is not a PDF.")

    try:
        document = pymupdf.open(path, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several exception types for damaged files
        raise InvalidPDFError() from exc

    with document:
        if document.needs_pass:
            raise EncryptedPDFError()
        if document.page_count == 0:
            raise EmptyPDFError()
        if document.page_count > max_pages:
            raise PDFError(f"The PDF has {document.page_count} pages; the limit is {max_pages}.")

        raw_pages: list[str] = []
        ocr_flags: list[bool] = []
        warnings: list[str] = []
        first_lines: list[dict] = []
        failed = 0
        for index in range(document.page_count):
            used_ocr = False
            try:
                page = document[index]
                text = page.get_text("text")
                if index == 0:
                    first_lines = _first_page_lines(page)
                if ocr and len(text.strip()) < MIN_CHARS_PER_PAGE:
                    try:
                        text, used_ocr = _ocr_page(page, ocr_language), True
                    except Exception as exc:
                        logger.warning("OCR failed on page %s: %s", index + 1, exc)
                        warnings.append(f"OCR failed on page {index + 1}. Is Tesseract installed?")
            except Exception as exc:
                logger.warning("Could not read page %s: %s", index + 1, exc)
                warnings.append(f"Page {index + 1} could not be read.")
                text, failed = "", failed + 1
            raw_pages.append(text)
            ocr_flags.append(used_ocr)

        if failed == document.page_count:
            raise InvalidPDFError()
        metadata = {k: v for k, v in (document.metadata or {}).items() if v}
        total_pages = document.page_count

    texts = remove_repeated_lines([clean_text(t) for t in raw_pages])
    pages = [
        PageText(page_number=i + 1, text=t, char_count=len(t), ocr_used=ocr_flags[i])
        for i, t in enumerate(texts)
    ]
    total_characters = sum(p.char_count for p in pages)
    scanned = total_characters < MIN_CHARS_PER_PAGE * total_pages
    if scanned:
        warnings.append("Very little text was found. This looks like a scanned PDF and needs OCR.")

    return ExtractedDocument(
        filename=path.name,
        total_pages=total_pages,
        total_characters=total_characters,
        metadata=metadata,
        pages=pages,
        full_text="\n\n".join(p.text for p in pages if p.text),
        is_probably_scanned=scanned,
        first_page_lines=first_lines,
        warnings=warnings,
    )


def save_as_json(document: ExtractedDocument, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(document.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract text from a PDF into JSON.")
    parser.add_argument("pdf", help="path to the PDF file")
    parser.add_argument("--output", help="JSON file to write (default: outputs/<name>.json)")
    parser.add_argument("--ocr", action="store_true", help="use Tesseract OCR on empty pages")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    try:
        document = extract_pdf(args.pdf, ocr=args.ocr)
        output = args.output or Path("outputs") / f"{Path(args.pdf).stem}.json"
        saved = save_as_json(document, output)
    except PDFError as exc:
        print(f"ERROR: {exc.message}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not write the output file: {exc}", file=sys.stderr)
        return 1

    print(f"File            : {document.filename}")
    print(f"Pages           : {document.total_pages}")
    print(f"Characters      : {document.total_characters}")
    print(f"Probably scanned: {'yes' if document.is_probably_scanned else 'no'}")
    for warning in document.warnings:
        print(f"Warning         : {warning}")
    print(f"Saved JSON to   : {saved}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
