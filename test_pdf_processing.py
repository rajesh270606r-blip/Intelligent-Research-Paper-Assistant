import json

import pymupdf
import pytest

from app.errors import EmptyPDFError, EncryptedPDFError, InvalidPDFError, PDFNotFoundError
from app.services.metadata_extractor import extract_metadata
from app.services.pdf_processor import extract_pdf, main
from app.services.section_identifier import detect_heading, identify_sections
from app.services.text_chunker import chunk_segments
from app.services.text_cleaner import clean_text, remove_repeated_lines


def test_extracts_pages_and_metadata(sample_pdfs):
    document = extract_pdf(sample_pdfs[0])
    assert document.total_pages == 2
    assert [p.page_number for p in document.pages] == [1, 2]
    assert "91.4 percent" in document.pages[1].text
    assert document.total_characters == sum(p.char_count for p in document.pages)
    assert not document.is_probably_scanned
    segments = identify_sections([(p.page_number, p.text) for p in document.pages])
    metadata = extract_metadata(document, segments)
    assert metadata.title == "Lightweight CNNs for Leaf Disease Detection"
    assert metadata.authors == ["Asha Example", "Ravi Sample"]
    assert metadata.abstract.startswith("We study")


def test_sections_and_chunks_keep_page_numbers(sample_pdfs):
    document = extract_pdf(sample_pdfs[0])
    segments = identify_sections([(p.page_number, p.text) for p in document.pages])
    assert {"Abstract", "Methodology", "Results", "Limitations"} <= {s.section for s in segments}
    chunks = chunk_segments(segments, size=30, overlap=5)
    results = [c for c in chunks if c.section == "Results"]
    assert results and all(c.page == 2 for c in results)
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))


def test_cli_writes_json(sample_pdfs, tmp_path, capsys):
    output = tmp_path / "out.json"
    assert main([str(sample_pdfs[0]), "--output", str(output)]) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["total_pages"] == 2 and data["pages"][0]["page_number"] == 1
    assert "Pages           : 2" in capsys.readouterr().out


def test_missing_wrong_type_and_corrupt_files(tmp_path):
    with pytest.raises(PDFNotFoundError):
        extract_pdf(tmp_path / "nope.pdf")
    text = tmp_path / "a.txt"
    text.write_text("hello")
    with pytest.raises(InvalidPDFError):
        extract_pdf(text)
    for name, content in (("empty.pdf", b""), ("fake.pdf", b"not a pdf"), ("broken.pdf", b"%PDF-1.7\ngarbage")):
        path = tmp_path / name
        path.write_bytes(content)
        with pytest.raises((InvalidPDFError, EmptyPDFError)):
            extract_pdf(path)
    assert main([str(tmp_path / "fake.pdf")]) == 1


def test_encrypted_pdf(tmp_path):
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "secret")
    path = tmp_path / "locked.pdf"
    document.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    with pytest.raises(EncryptedPDFError):
        extract_pdf(path)


def test_scanned_pdf_is_detected(tmp_path):
    document = pymupdf.open()
    document.new_page()
    path = tmp_path / "scan.pdf"
    document.save(path)
    result = extract_pdf(path)
    assert result.is_probably_scanned and result.warnings


def test_cleaning():
    assert clean_text("classi-\nfication   of\n\n\n\nﬁelds") == "classification of\n\nfields"
    pages = [f"Journal of Tests\nbody {i} text\nPage {i}" for i in range(1, 5)]
    assert remove_repeated_lines(pages) == [f"body {i} text" for i in range(1, 5)]


def test_heading_detection():
    assert detect_heading("IV. RESULTS") == "Results"
    assert detect_heading("2.1 Related Work") == "Related Work"
    assert detect_heading("results") is None
    assert detect_heading("The results show that the model works well.") is None


def test_chunker_rejects_bad_overlap():
    with pytest.raises(ValueError):
        chunk_segments([], size=10, overlap=10)


def test_numbered_references_stay_in_references():
    page = "References\n1. Smith and others\n2. Deep Residual Learning\nmore reference text here"
    segments = identify_sections([(1, page)])
    assert {s.section for s in segments} == {"References"}
    assert chunk_segments(segments) == []
