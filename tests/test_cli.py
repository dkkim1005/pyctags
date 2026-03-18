from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def indexed_project(tmp_path: Path) -> Path:
    """Create a temp project with fixtures and run indexing."""
    proj = tmp_path / "project"
    shutil.copytree(FIXTURES_DIR, proj)
    subprocess.run(
        [sys.executable, "-m", "pyctags", "index", "--root", str(proj)],
        check=True,
        cwd=str(proj),
    )
    return proj


def test_cli_index(tmp_path: Path):
    proj = tmp_path / "project"
    shutil.copytree(FIXTURES_DIR, proj)
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "index", "--root", str(proj)],
        capture_output=True,
        text=True,
        cwd=str(proj),
    )
    assert result.returncode == 0
    assert (proj / ".pyctags.db").exists()


def test_cli_lookup_json(indexed_project: Path):
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "lookup", "MyClass", "--json"],
        capture_output=True,
        text=True,
        cwd=str(indexed_project),
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert len(data) >= 1
    assert "name" in data[0]
    assert "filename" in data[0]
    assert "cmd" in data[0]


def test_cli_callers_json(indexed_project: Path):
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "callers", "process", "--json"],
        capture_output=True,
        text=True,
        cwd=str(indexed_project),
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)


def test_cli_includers_json(indexed_project: Path):
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "includers", "sample_includes.h", "--json"],
        capture_output=True,
        text=True,
        cwd=str(indexed_project),
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert len(data) >= 1


def test_cli_find_header_json(indexed_project: Path):
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "find-header", "sample_includes.h", "--json"],
        capture_output=True,
        text=True,
        cwd=str(indexed_project),
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["cmd"] == "1"
    assert "sample_includes.h" in data[0]["filename"]


def test_cli_lookup_not_found(indexed_project: Path):
    result = subprocess.run(
        [sys.executable, "-m", "pyctags", "lookup", "nonexistent_symbol_xyz", "--json"],
        capture_output=True,
        text=True,
        cwd=str(indexed_project),
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data == []
