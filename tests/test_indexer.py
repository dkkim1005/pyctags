from __future__ import annotations

import shutil
from pathlib import Path

from pyctags.config import DB_NAME, IGNORE_NAME
from pyctags.db import Database
from pyctags.indexer import index_project

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_full_index(tmp_path: Path):
    # Copy fixtures to tmp dir
    proj = tmp_path / "project"
    shutil.copytree(FIXTURES_DIR, proj)

    db_path = proj / DB_NAME
    index_project(proj, db_path)

    db = Database(db_path)
    db.initialize()

    # Check that files were indexed
    files = db.get_all_files()
    assert len(files) >= 3  # sample.cpp, sample.cu, sample_includes.h

    # Check symbols exist
    results = db.lookup_symbol("main")
    assert len(results) >= 1

    results = db.lookup_symbol("MyClass")
    assert len(results) >= 1

    db.close()


def test_incremental_skip_unchanged(tmp_path: Path):
    proj = tmp_path / "project"
    shutil.copytree(FIXTURES_DIR, proj)
    db_path = proj / DB_NAME

    # First index
    index_project(proj, db_path)

    db = Database(db_path)
    db.initialize()
    files_before = db.get_all_files()

    # Second index — should skip all files
    index_project(proj, db_path)

    files_after = db.get_all_files()
    # Same files, same mtimes
    assert len(files_before) == len(files_after)
    db.close()


def test_deleted_file_cleanup(tmp_path: Path):
    proj = tmp_path / "project"
    shutil.copytree(FIXTURES_DIR, proj)
    db_path = proj / DB_NAME

    index_project(proj, db_path)

    # Delete a file
    (proj / "sample.cu").unlink()

    # Re-index
    index_project(proj, db_path)

    db = Database(db_path)
    db.initialize()

    # CUDA-specific symbols should be gone
    results = db.lookup_symbol("vectorAdd")
    assert len(results) == 0

    # C++ symbols should remain
    results = db.lookup_symbol("MyClass")
    assert len(results) >= 1

    db.close()


def _make_subdir_project(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Create a project with two subdirectories each containing a .cpp file."""
    proj = tmp_path / "project"
    sub_a = proj / "module_a"
    sub_b = proj / "module_b"
    sub_a.mkdir(parents=True)
    sub_b.mkdir(parents=True)

    (sub_a / "a.cpp").write_text("void funcA() {}\n")
    (sub_b / "b.cpp").write_text("void funcB() {}\n")
    return proj, sub_a, sub_b


def test_scoped_index_dir(tmp_path: Path):
    """Index only a subdirectory — verify only those files indexed."""
    proj, sub_a, sub_b = _make_subdir_project(tmp_path)
    db_path = proj / DB_NAME

    index_project(proj, db_path, search_dir=sub_a)

    db = Database(db_path)
    db.initialize()
    files = db.get_all_files()
    paths = [f.path for f in files]

    assert any("module_a" in p for p in paths)
    assert not any("module_b" in p for p in paths)
    db.close()


def test_scoped_index_preserves_outside(tmp_path: Path):
    """Index subdir, then re-index — files outside subdir not deleted."""
    proj, sub_a, sub_b = _make_subdir_project(tmp_path)
    db_path = proj / DB_NAME

    # First: full index
    index_project(proj, db_path)

    db = Database(db_path)
    db.initialize()
    assert len(db.get_all_files()) == 2
    db.close()

    # Second: scoped index of module_a only
    index_project(proj, db_path, search_dir=sub_a)

    db = Database(db_path)
    db.initialize()
    files = db.get_all_files()
    paths = [f.path for f in files]
    # Both modules should still be present
    assert any("module_a" in p for p in paths)
    assert any("module_b" in p for p in paths)
    db.close()


def test_symbolignore_excludes_files(tmp_path: Path):
    """Create .symbolignore — verify matching files are skipped."""
    proj = tmp_path / "project"
    proj.mkdir()

    (proj / "good.cpp").write_text("void good() {}\n")
    (proj / "bad.generated.cpp").write_text("void bad() {}\n")

    gen_dir = proj / "generated"
    gen_dir.mkdir()
    (gen_dir / "gen.cpp").write_text("void gen() {}\n")

    (proj / IGNORE_NAME).write_text("*.generated.cpp\ngenerated/\n")

    db_path = proj / DB_NAME
    index_project(proj, db_path)

    db = Database(db_path)
    db.initialize()
    files = db.get_all_files()
    paths = [f.path for f in files]

    assert len(files) == 1
    assert any("good.cpp" in p for p in paths)
    assert not any("bad.generated.cpp" in p for p in paths)
    assert not any("gen.cpp" in p for p in paths)
    db.close()
