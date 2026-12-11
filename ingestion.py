"""The processing pipeline for an uploaded PDF: extract -> sections -> chunks -> embeddings."""
import logging
from pathlib import Path

from app.config import Settings
from app.database.models import Chunk, Paper, new_id
from app.database.session import Database
from app.errors import AppError
from app.services.embedding import Embedder
from app.services.metadata_extractor import extract_metadata
from app.services.pdf_processor import extract_pdf, save_as_json
from app.services.section_identifier import identify_sections, section_names
from app.services.text_chunker import chunk_segments
from app.services.vector_store import VectorStore

logger = logging.getLogger(__name__)


def pdf_path(settings: Settings, paper_id: str) -> Path:
    # The name on disk is our own id, never the user's file name (prevents path traversal).
    return settings.upload_dir / f"{paper_id}.pdf"


def json_path(settings: Settings, paper_id: str) -> Path:
    return settings.output_dir / "extracted" / f"{paper_id}.json"


def process_paper(
    paper_id: str, db: Database, settings: Settings, embedder: Embedder, store: VectorStore
) -> None:
    """Runs in the background after an upload. Records success or failure on the paper."""
    with db.session() as session:
        paper = session.get(Paper, paper_id)
        if paper is None:
            return
        try:
            document = extract_pdf(
                pdf_path(settings, paper_id),
                max_pages=settings.max_pages,
                ocr=settings.ocr_enabled,
                ocr_language=settings.ocr_language,
            )
            document.filename = paper.filename
            save_as_json(document, json_path(settings, paper_id))
            if document.is_probably_scanned:
                raise AppError(
                    "No meaningful text found. This looks like a scanned PDF; "
                    "install Tesseract and set OCR_ENABLED=true."
                )
            segments = identify_sections([(p.page_number, p.text) for p in document.pages])
            metadata = extract_metadata(document, segments)
            pieces = chunk_segments(segments, settings.chunk_words, settings.chunk_overlap_words)
            if not pieces:
                raise AppError("No usable text was found in this PDF.")
            vectors = embedder.embed_documents([p.text for p in pieces])

            chunks = [
                Chunk(id=new_id(), paper_id=paper_id, ordinal=p.ordinal, page=p.page,
                      section=p.section, text=p.text)
                for p in pieces
            ]
            store.upsert(
                [c.id for c in chunks],
                vectors,
                [
                    {"user_id": paper.user_id, "paper_id": paper_id, "page": c.page,
                     "section": c.section, "title": metadata.title, "text": c.text}
                    for c in chunks
                ],
            )
            paper.title = metadata.title
            paper.authors = metadata.authors
            paper.year = metadata.year
            paper.doi = metadata.doi
            paper.abstract = metadata.abstract
            paper.page_count = document.total_pages
            paper.char_count = document.total_characters
            paper.sections = section_names(segments)
            session.add_all(chunks)
            paper.status, paper.error = "ready", None
            session.commit()
        except Exception as exc:
            session.rollback()
            if isinstance(exc, AppError):
                message = exc.message
            else:
                logger.exception("Processing failed for paper %s", paper_id)
                message = "Processing failed. See the server log."
            paper = session.get(Paper, paper_id)
            if paper:
                paper.status, paper.error = "failed", message
                session.commit()
                try:  # remove any half-stored vectors; failure here must not hide the real error
                    store.delete_paper(paper.user_id, paper_id)
                except Exception:
                    logger.exception("Could not clean up vectors for paper %s", paper_id)
