"""Phase 0 smoke test: verify project layout, .gitignore, .env.example, and core imports."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_required_directories_exist():
    for folder in ["data", "data/processed", "scripts", "backend", "frontend", "tests", "docs"]:
        assert (ROOT / folder).is_dir(), f"Missing directory: {folder}"


def test_gitignore_hides_env():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert ".venv/" in gitignore


def test_env_example_exists():
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "DATABASE_URL=" in env_example
    assert "GROQ_API_KEY=" in env_example
    assert "CHROMA_PERSIST_DIR=" in env_example


def test_core_imports():
    import pymupdf  # noqa: F401
    import pdfplumber  # noqa: F401
    import pandas  # noqa: F401
    import openpyxl  # noqa: F401
    import fastapi  # noqa: F401
    import dotenv  # noqa: F401
    import sqlalchemy  # noqa: F401
