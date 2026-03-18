from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pyctags import __version__
from pyctags.config import DB_NAME, find_project_root
from pyctags.db import PRIMITIVE_TYPES, Database


def _is_primitive_type(type_name: str | None) -> bool:
    if type_name is None:
        return False
    return type_name in PRIMITIVE_TYPES


def _get_db(root: Path | None = None) -> Database:
    r = root or find_project_root()
    db = Database(r / DB_NAME)
    db.initialize()
    return db


def cmd_index(args: argparse.Namespace) -> None:
    from pyctags.indexer import index_project

    root = Path(args.root).resolve() if args.root else find_project_root()
    db_path = root / DB_NAME
    search_dir = Path(args.dir).resolve() if args.dir else None
    index_project(root, db_path, force=args.force, search_dir=search_dir)


def cmd_lookup(args: argparse.Namespace) -> None:
    db = _get_db()
    kinds = [args.kind] if args.kind else None
    results = db.lookup_symbol(args.name, kinds=kinds)

    if args.resolve:
        combined: list[dict] = []
        seen: set[tuple[str, str, str]] = set()
        for r in results:
            key = (r["name"], r.get("filename", ""), r.get("cmd", ""))
            if key not in seen:
                seen.add(key)
                combined.append(r)
            ut = r.get("underlying_type")
            if ut:
                for rr in db.resolve_auto_type(ut):
                    rkey = (rr["name"], rr.get("filename", ""), rr.get("cmd", ""))
                    if rkey not in seen:
                        seen.add(rkey)
                        combined.append(rr)
        results = combined

    db.close()
    if args.json:
        json.dump(results, sys.stdout)
    else:
        for r in results:
            ut = r.get("underlying_type")
            suffix = f" -> {ut}" if ut else ""
            print(f"{r['filename']}:{r['cmd']}:{r['kind']}:{r['name']}{suffix}")
            if _is_primitive_type(ut):
                print(f"  note: '{r['name']}' is an alias for primitive type '{ut}'", file=sys.stderr)


def cmd_callers(args: argparse.Namespace) -> None:
    db = _get_db()
    results = db.find_callers(args.name)
    db.close()
    if args.json:
        json.dump(results, sys.stdout)
    else:
        for r in results:
            print(f"{r['filename']}:{r['lnum']}:{r['text']}")


def cmd_includers(args: argparse.Namespace) -> None:
    db = _get_db()
    results = db.find_includers(args.header)
    db.close()
    if args.json:
        json.dump(results, sys.stdout)
    else:
        for r in results:
            print(f"{r['filename']}:{r['lnum']}:{r['text']}")


def cmd_find_header(args: argparse.Namespace) -> None:
    db = _get_db()
    results = db.find_header(args.header)
    db.close()
    if args.json:
        json.dump(results, sys.stdout)
    else:
        for r in results:
            print(r["filename"])


def cmd_symbols(args: argparse.Namespace) -> None:
    db = _get_db()
    file_path = str(Path(args.file).resolve())
    results = db.find_symbols_in_file(file_path)
    db.close()
    if args.json:
        json.dump(results, sys.stdout)
    else:
        for r in results:
            scope = f" [{r['scope']}]" if r["scope"] else ""
            sig = r["signature"] or ""
            ut = r.get("underlying_type")
            ut_suffix = f" -> {ut}" if ut else ""
            print(f"{r['line']}:{r['kind']}:{r['name']}{sig}{ut_suffix}{scope}")


def cmd_resolve(args: argparse.Namespace) -> None:
    db = _get_db()
    results = db.lookup_symbol(args.name)
    if args.file:
        file_path = str(Path(args.file).resolve())
        results = [r for r in results if r["filename"] == file_path]

    resolved: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for r in results:
        ut = r.get("underlying_type")
        if ut:
            for rr in db.resolve_auto_type(ut):
                key = (rr["name"], rr.get("filename", ""), rr.get("cmd", ""))
                if key not in seen:
                    seen.add(key)
                    resolved.append(rr)

    db.close()
    if args.json:
        json.dump(resolved, sys.stdout)
    else:
        for r in resolved:
            print(f"{r['filename']}:{r['cmd']}:{r['kind']}:{r['name']}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="pyctags", description="C++/CUDA symbol indexer")
    parser.add_argument("--version", action="version", version=f"pyctags {__version__}")
    sub = parser.add_subparsers(dest="command")

    # index
    p_idx = sub.add_parser("index", help="Index/re-index a project")
    p_idx.add_argument("--root", help="Project root directory")
    p_idx.add_argument("--dir", help="Restrict indexing to a subdirectory")
    p_idx.add_argument("--force", action="store_true", help="Force full re-index")
    p_idx.set_defaults(func=cmd_index)

    # lookup
    p_look = sub.add_parser("lookup", help="Find symbols by name")
    p_look.add_argument("name", help="Symbol name to look up")
    p_look.add_argument("--kind", help="Filter by kind (function, class, etc.)")
    p_look.add_argument("--resolve", action="store_true",
                         help="Follow auto/typedef types to their definitions")
    p_look.add_argument("--json", action="store_true", help="Output JSON for Vim tagfunc")
    p_look.set_defaults(func=cmd_lookup)

    # callers
    p_call = sub.add_parser("callers", help="Find callers of a function")
    p_call.add_argument("name", help="Function name")
    p_call.add_argument("--json", action="store_true", help="Output JSON for Vim quickfix")
    p_call.set_defaults(func=cmd_callers)

    # includers
    p_inc = sub.add_parser("includers", help="Find files including a header")
    p_inc.add_argument("header", help="Header file name")
    p_inc.add_argument("--json", action="store_true", help="Output JSON for Vim quickfix")
    p_inc.set_defaults(func=cmd_includers)

    # find-header
    p_fh = sub.add_parser("find-header", help="Resolve a header path to indexed files")
    p_fh.add_argument("header", help="Header path from #include directive")
    p_fh.add_argument("--json", action="store_true", help="Output JSON")
    p_fh.set_defaults(func=cmd_find_header)

    # symbols
    p_sym = sub.add_parser("symbols", help="List symbols in a file")
    p_sym.add_argument("file", help="Source file path")
    p_sym.add_argument("--json", action="store_true", help="Output JSON")
    p_sym.set_defaults(func=cmd_symbols)

    # resolve
    p_res = sub.add_parser("resolve", help="Resolve a symbol to its type definition")
    p_res.add_argument("name", help="Symbol name")
    p_res.add_argument("--file", help="File context for disambiguation")
    p_res.add_argument("--json", action="store_true")
    p_res.set_defaults(func=cmd_resolve)

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        sys.exit(1)
    args.func(args)
