from __future__ import annotations

import os
import sys
from pathlib import Path

from pyctags.config import collect_source_files, load_config, load_ignore_patterns
from pyctags.db import Database
from pyctags.parser import parse_file


def index_project(
    root: Path,
    db_path: Path,
    force: bool = False,
    search_dir: Path | None = None,
) -> None:
    """Index or incrementally re-index source files.

    Args:
        root: Project root directory (where config and DB live).
        db_path: Path to the SQLite database.
        force: Force full re-index of all files.
        search_dir: If set, restrict file discovery to this subdirectory
            and only manage DB entries within its boundary.
    """
    if search_dir is not None:
        search_dir = search_dir.resolve()
        root_resolved = root.resolve()
        if not (search_dir == root_resolved or str(search_dir).startswith(str(root_resolved) + os.sep)):
            raise ValueError(f"--dir {search_dir} is not under project root {root_resolved}")

    cfg = load_config(root)
    db = Database(db_path)
    db.initialize()

    ignore_patterns = load_ignore_patterns(root)
    crawl_root = search_dir if search_dir else root

    source_files = collect_source_files(
        crawl_root,
        cfg["extensions"],
        cfg["exclude"],
        ignore_patterns=ignore_patterns,
        ignore_root=root,
    )
    existing = {rec.path: rec for rec in db.get_all_files()}

    # Determine which files need re-indexing
    to_index: list[tuple[Path, str, float]] = []
    seen_paths: set[str] = set()

    for fpath in source_files:
        abs_path = str(fpath.resolve())
        seen_paths.add(abs_path)
        mtime = fpath.stat().st_mtime

        if not force:
            rec = existing.get(abs_path)
            if rec and rec.mtime == mtime:
                continue  # unchanged

        to_index.append((fpath, abs_path, mtime))

    conn = db.conn
    try:
        # Remove files that no longer exist on disk (scoped to search_dir if set).
        deleted = 0
        search_dir_prefix = str(search_dir) + os.sep if search_dir else None
        for abs_path, rec in existing.items():
            if search_dir_prefix and not (
                abs_path.startswith(search_dir_prefix) or abs_path == str(search_dir)
            ):
                continue  # outside scope — preserve
            if abs_path not in seen_paths:
                db.delete_file(rec.id, commit=False)  # type: ignore[arg-type]
                deleted += 1

        if deleted:
            print(f"Removed {deleted} deleted file(s)", file=sys.stderr)

        if not to_index:
            conn.commit()
            print(f"All {len(source_files)} files up to date", file=sys.stderr)
            return

        print(f"Indexing {len(to_index)}/{len(source_files)} files...", file=sys.stderr)

        # Keep the complete update atomic and avoid an fsync for every file.
        for i, (fpath, abs_path, mtime) in enumerate(to_index, 1):
            content = fpath.read_bytes()

            old_rec = existing.get(abs_path)
            if old_rec:
                db.delete_file(old_rec.id, commit=False)  # type: ignore[arg-type]

            file_id = db.upsert_file(abs_path, mtime, commit=False)
            symbols, calls, includes = parse_file(file_id, content)

            db.insert_symbols(symbols)
            db.insert_calls(calls)
            db.insert_includes(includes)

            if i % 100 == 0 or i == len(to_index):
                print(f"  [{i}/{len(to_index)}]", file=sys.stderr)

        conn.commit()
        print("Done.", file=sys.stderr)
    except BaseException:
        conn.rollback()
        raise
    finally:
        db.close()
