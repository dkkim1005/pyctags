from __future__ import annotations

from pathlib import Path

import pytest

from pyctags.db import Database

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_cpp() -> bytes:
    return (FIXTURES_DIR / "sample.cpp").read_bytes()


@pytest.fixture
def sample_auto_cpp() -> bytes:
    return (FIXTURES_DIR / "sample_auto.cpp").read_bytes()


@pytest.fixture
def sample_cu() -> bytes:
    return (FIXTURES_DIR / "sample.cu").read_bytes()


@pytest.fixture
def tmp_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test.db")
    db.initialize()
    yield db  # type: ignore[misc]
    db.close()
