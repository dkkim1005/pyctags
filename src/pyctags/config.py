from __future__ import annotations

import fnmatch
import json
import os
from pathlib import Path

DEFAULT_EXTENSIONS = frozenset(
    [".cpp", ".cc", ".cxx", ".C", ".c", ".h", ".hpp", ".hxx", ".cu", ".cuh"]
)
DEFAULT_EXCLUDE = frozenset(["build", ".git", "third_party", "__pycache__", ".cache"])
DB_NAME = ".pyctags.db"
CONFIG_NAME = ".pyctags.json"
IGNORE_NAME = ".symbolignore"


def find_project_root(start: str | None = None) -> Path:
    """Walk up from `start` (default: cwd) looking for .pyctags.db or .pyctags.json or .git."""
    p = Path(start) if start else Path.cwd()
    for d in [p, *p.parents]:
        if (d / DB_NAME).exists() or (d / CONFIG_NAME).exists() or (d / ".git").exists():
            return d
    return p


def load_config(root: Path) -> dict:
    cfg_path = root / CONFIG_NAME
    cfg: dict = {}
    if cfg_path.exists():
        with open(cfg_path) as f:
            cfg = json.load(f)
    return {
        "extensions": set(cfg.get("extensions", DEFAULT_EXTENSIONS)),
        "exclude": set(cfg.get("exclude", DEFAULT_EXCLUDE)),
        "db_name": cfg.get("db_name", DB_NAME),
    }


def load_ignore_patterns(root: Path) -> list[str]:
    """Read .symbolignore from root, return list of non-empty, non-comment lines."""
    ignore_path = root / IGNORE_NAME
    if not ignore_path.exists():
        return []
    lines = ignore_path.read_text().splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def is_ignored(path: Path, root: Path, patterns: list[str]) -> bool:
    """Check if path matches any ignore pattern relative to root.

    Patterns ending with '/' match directory components only.
    Other patterns match against the full relative POSIX path and each path component.
    """
    rel = path.relative_to(root).as_posix()
    parts = Path(rel).parts
    for pat in patterns:
        if pat.endswith("/"):
            # Directory-only pattern: match against each directory component
            dir_pat = pat.rstrip("/")
            for part in parts:
                if fnmatch.fnmatch(part, dir_pat):
                    return True
        else:
            # Match against full relative path and each component
            if fnmatch.fnmatch(rel, pat):
                return True
            for part in parts:
                if fnmatch.fnmatch(part, pat):
                    return True
    return False


def collect_source_files(
    root: Path,
    extensions: set[str],
    exclude: set[str],
    ignore_patterns: list[str] | None = None,
    ignore_root: Path | None = None,
) -> list[Path]:
    """Recursively collect source files under root, respecting exclude patterns.

    Args:
        root: Directory to walk for file discovery.
        extensions: File extensions to include.
        exclude: Directory names to exclude (simple name matching).
        ignore_patterns: Glob patterns from .symbolignore.
        ignore_root: Root for computing relative paths in ignore matching.
            Defaults to root if not provided.
    """
    patterns = ignore_patterns or []
    ig_root = ignore_root or root
    extension_suffixes = tuple(extensions)
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune excluded directories in-place
        dirnames[:] = [d for d in dirnames if d not in exclude]
        # Additionally prune directories matching ignore patterns
        if patterns:
            dirnames[:] = [
                d for d in dirnames
                if not is_ignored(Path(dirpath) / d, ig_root, patterns)
            ]
        for fname in filenames:
            if fname.endswith(extension_suffixes):
                fpath = Path(dirpath) / fname
                if patterns and is_ignored(fpath, ig_root, patterns):
                    continue
                files.append(fpath)
    return files
