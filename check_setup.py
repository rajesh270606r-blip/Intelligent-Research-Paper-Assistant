"""Check that your computer is ready.   python scripts/check_setup.py [--gemini] [--embeddings]"""
import argparse
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PACKAGES = ["fastapi", "uvicorn", "pydantic_settings", "pymupdf", "google.genai",
            "sentence_transformers", "qdrant_client", "sqlalchemy", "alembic", "argon2"]


def report(ok: bool, label: str, detail: str = "") -> bool:
    print(f"[{'OK' if ok else '!!'}] {label} {detail}".rstrip())
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true", help="make one small real Gemini call")
    parser.add_argument("--embeddings", action="store_true", help="download and run the embedding model")
    args = parser.parse_args()

    ok = report((3, 11) <= sys.version_info[:2] <= (3, 13), "Python", sys.version.split()[0])
    ok &= report(sys.prefix != sys.base_prefix, "Virtual environment is active")
    for name in PACKAGES:
        try:
            importlib.import_module(name)
            report(True, name)
        except Exception as exc:
            ok = report(False, name, f"({type(exc).__name__}: run pip install -r requirements.txt)")
    if not ok:
        return 1

    from app.config import get_settings

    settings = get_settings()
    has_key = bool(settings.gemini_api_key.get_secret_value())
    report(has_key, "GEMINI_API_KEY", "is set" if has_key else "is missing in backend/.env")

    if args.embeddings:
        from app.services.embedding import build_embedder
        from app.services.gemini_service import GeminiService

        try:
            vector = build_embedder(settings, GeminiService(settings).client).embed_query("hello")
            report(True, "Embedding model", f"vector length {len(vector)}")
        except Exception as exc:
            ok = report(False, "Embedding model", str(exc))
    if args.gemini:
        from pydantic import BaseModel

        from app.services.gemini_service import GeminiService

        class Ping(BaseModel):
            word: str

        try:
            reply = GeminiService(settings).generate("Return the word 'ready'.", Ping)
            report(True, "Gemini call", reply.word)
        except Exception as exc:
            ok = report(False, "Gemini call", str(exc))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
