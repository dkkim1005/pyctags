from __future__ import annotations

from pathlib import Path

from pyctags.config import is_ignored, load_ignore_patterns


def test_load_ignore_patterns(tmp_path: Path):
    ignore_file = tmp_path / ".symbolignore"
    ignore_file.write_text(
        "# Comment line\n"
        "\n"
        "*.generated.cpp\n"
        "build/\n"
        "  vendor/boost/*  \n"
    )
    patterns = load_ignore_patterns(tmp_path)
    assert patterns == ["*.generated.cpp", "build/", "vendor/boost/*"]


def test_load_ignore_patterns_missing(tmp_path: Path):
    assert load_ignore_patterns(tmp_path) == []


def test_is_ignored_file_pattern(tmp_path: Path):
    patterns = ["*.generated.cpp"]
    fpath = tmp_path / "src" / "foo.generated.cpp"
    assert is_ignored(fpath, tmp_path, patterns) is True

    fpath2 = tmp_path / "src" / "foo.cpp"
    assert is_ignored(fpath2, tmp_path, patterns) is False


def test_is_ignored_dir_pattern(tmp_path: Path):
    patterns = ["external/"]
    dpath = tmp_path / "external" / "lib.cpp"
    assert is_ignored(dpath, tmp_path, patterns) is True

    dpath2 = tmp_path / "src" / "external_utils.cpp"
    assert is_ignored(dpath2, tmp_path, patterns) is False


def test_is_ignored_path_pattern(tmp_path: Path):
    patterns = ["vendor/boost/*"]
    fpath = tmp_path / "vendor" / "boost" / "shared_ptr.hpp"
    assert is_ignored(fpath, tmp_path, patterns) is True

    fpath2 = tmp_path / "vendor" / "fmt" / "format.h"
    assert is_ignored(fpath2, tmp_path, patterns) is False
