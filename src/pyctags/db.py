from __future__ import annotations

import sqlite3
from pathlib import Path

from pyctags.models import CallRef, FileRecord, IncludeRef, Symbol

PRIMITIVE_TYPES = frozenset({
    "bool", "char", "short", "int", "long", "float", "double", "void",
    "signed", "unsigned", "signed char", "unsigned char",
    "signed short", "unsigned short", "signed int", "unsigned int",
    "signed long", "unsigned long", "long long", "signed long long",
    "unsigned long long", "long double", "wchar_t", "char8_t",
    "char16_t", "char32_t", "size_t", "ptrdiff_t", "int8_t", "int16_t",
    "int32_t", "int64_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t",
})

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    mtime REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS symbols (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    line INTEGER NOT NULL,
    col INTEGER NOT NULL,
    scope TEXT,
    signature TEXT,
    underlying_type TEXT,
    is_definition INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY,
    caller_file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    caller_line INTEGER NOT NULL,
    callee_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS includes (
    id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    included_path TEXT NOT NULL,
    line INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_symbols_name ON symbols(name);
CREATE INDEX IF NOT EXISTS idx_symbols_file_id ON symbols(file_id);
CREATE INDEX IF NOT EXISTS idx_symbols_kind ON symbols(kind);
CREATE INDEX IF NOT EXISTS idx_calls_callee ON calls(callee_name);
CREATE INDEX IF NOT EXISTS idx_calls_caller_file ON calls(caller_file_id);
CREATE INDEX IF NOT EXISTS idx_includes_path ON includes(included_path);
CREATE INDEX IF NOT EXISTS idx_includes_file ON includes(file_id);
"""


class Database:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def initialize(self) -> None:
        self.conn.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        try:
            self.conn.execute("ALTER TABLE symbols ADD COLUMN underlying_type TEXT")
            self.conn.commit()
        except sqlite3.OperationalError:
            pass  # column already exists

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    # --- File operations ---

    def get_file(self, path: str) -> FileRecord | None:
        row = self.conn.execute(
            "SELECT id, path, mtime FROM files WHERE path = ?", (path,)
        ).fetchone()
        if row is None:
            return None
        return FileRecord(id=row["id"], path=row["path"], mtime=row["mtime"])

    def get_all_files(self) -> list[FileRecord]:
        rows = self.conn.execute("SELECT id, path, mtime FROM files").fetchall()
        return [FileRecord(id=r["id"], path=r["path"], mtime=r["mtime"]) for r in rows]

    def upsert_file(self, path: str, mtime: float, *, commit: bool = True) -> int:
        self.conn.execute(
            "INSERT INTO files (path, mtime) VALUES (?, ?) "
            "ON CONFLICT(path) DO UPDATE SET mtime = excluded.mtime",
            (path, mtime),
        )
        if commit:
            self.conn.commit()
        row = self.conn.execute("SELECT id FROM files WHERE path = ?", (path,)).fetchone()
        return row[0]

    def delete_file(self, file_id: int, *, commit: bool = True) -> None:
        self.conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
        if commit:
            self.conn.commit()

    # --- Batch inserts ---

    def insert_symbols(self, symbols: list[Symbol]) -> None:
        self.conn.executemany(
            "INSERT INTO symbols (name, kind, file_id, line, col, scope, signature, underlying_type, is_definition) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (s.name, s.kind, s.file_id, s.line, s.col, s.scope, s.signature, s.underlying_type, int(s.is_definition))
                for s in symbols
            ],
        )

    def insert_calls(self, calls: list[CallRef]) -> None:
        self.conn.executemany(
            "INSERT INTO calls (caller_file_id, caller_line, callee_name) VALUES (?, ?, ?)",
            [(c.caller_file_id, c.caller_line, c.callee_name) for c in calls],
        )

    def insert_includes(self, includes: list[IncludeRef]) -> None:
        self.conn.executemany(
            "INSERT INTO includes (file_id, included_path, line) VALUES (?, ?, ?)",
            [(i.file_id, i.included_path, i.line) for i in includes],
        )

    # --- Query methods ---

    def lookup_symbol(self, name: str, kinds: list[str] | None = None) -> list[dict]:
        """Find symbols by name. Returns dicts matching Vim tagfunc format."""
        if kinds:
            placeholders = ",".join("?" * len(kinds))
            rows = self.conn.execute(
                f"SELECT s.name, s.kind, s.line, s.scope, s.signature, s.underlying_type, s.is_definition, f.path "
                f"FROM symbols s JOIN files f ON s.file_id = f.id "
                f"WHERE s.name = ? AND s.kind IN ({placeholders}) "
                f"ORDER BY s.is_definition DESC, f.path",
                (name, *kinds),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT s.name, s.kind, s.line, s.scope, s.signature, s.underlying_type, s.is_definition, f.path "
                "FROM symbols s JOIN files f ON s.file_id = f.id "
                "WHERE s.name = ? "
                "ORDER BY s.is_definition DESC, f.path",
                (name,),
            ).fetchall()

        return [
            {
                "name": row["name"],
                "filename": row["path"],
                "cmd": str(row["line"]),
                "kind": row["kind"][0],  # single char: f, c, s, e, m, t, n, v
                "underlying_type": row["underlying_type"],
            }
            for row in rows
        ]

    def find_callers(self, func_name: str) -> list[dict]:
        """Find call sites of a function. Returns quickfix-compatible dicts."""
        rows = self.conn.execute(
            "SELECT f.path, c.caller_line, c.callee_name "
            "FROM calls c JOIN files f ON c.caller_file_id = f.id "
            "WHERE c.callee_name = ? "
            "ORDER BY f.path, c.caller_line",
            (func_name,),
        ).fetchall()
        return [
            {"filename": row["path"], "lnum": row["caller_line"], "text": row["callee_name"]}
            for row in rows
        ]

    def find_includers(self, header: str) -> list[dict]:
        """Find files that include a header. Matches against the end of included_path."""
        rows = self.conn.execute(
            "SELECT f.path, i.line "
            "FROM includes i JOIN files f ON i.file_id = f.id "
            "WHERE i.included_path = ? OR i.included_path LIKE ? "
            "ORDER BY f.path, i.line",
            (header, f"%/{header}"),
        ).fetchall()
        return [
            {"filename": row["path"], "lnum": row["line"], "text": f"#include {header}"}
            for row in rows
        ]

    def find_header(self, header: str) -> list[dict]:
        """Resolve a header include path to indexed file(s) by suffix match."""
        rows = self.conn.execute(
            "SELECT path FROM files WHERE path LIKE ? OR path = ? ORDER BY path",
            (f"%/{header}", header),
        ).fetchall()
        return [{"filename": row["path"], "cmd": "1"} for row in rows]

    def resolve_auto_type(self, underlying_type: str, depth: int = 0) -> list[dict]:
        """Resolve an underlying_type encoding to the actual type definition symbols."""
        if depth > 5:
            return []

        if underlying_type.startswith("auto:template:"):
            type_name = underlying_type.split(":", 2)[2]
            return self.lookup_symbol(type_name, kinds=["class", "struct", "enum", "typedef"])

        elif underlying_type.startswith("auto:call:"):
            func_name = underlying_type.split(":", 2)[2]
            funcs = self.lookup_symbol(func_name, kinds=["function"])
            if funcs:
                ret_type = funcs[0].get("underlying_type")
                if ret_type and ret_type not in PRIMITIVE_TYPES:
                    base_type = ret_type.rstrip("*").rstrip("&").strip()
                    return self.lookup_symbol(base_type, kinds=["class", "struct", "enum", "typedef"])
            return funcs  # fallback to the function itself

        elif underlying_type.startswith("auto:id:"):
            var_name = underlying_type.split(":", 2)[2]
            var_syms = self.lookup_symbol(var_name, kinds=["variable"])
            if var_syms and var_syms[0].get("underlying_type"):
                return self.resolve_auto_type(var_syms[0]["underlying_type"], depth + 1)
            return var_syms

        else:
            # Plain type name (from typed variables or resolved chains)
            if underlying_type not in PRIMITIVE_TYPES:
                base = underlying_type.rstrip("*").rstrip("&").strip()
                return self.lookup_symbol(base, kinds=["class", "struct", "enum", "typedef"])
            return []

    def find_symbols_in_file(self, file_path: str) -> list[dict]:
        """List all symbols in a file."""
        rows = self.conn.execute(
            "SELECT s.name, s.kind, s.line, s.scope, s.signature, s.underlying_type "
            "FROM symbols s JOIN files f ON s.file_id = f.id "
            "WHERE f.path = ? "
            "ORDER BY s.line",
            (file_path,),
        ).fetchall()
        return [
            {
                "name": row["name"],
                "kind": row["kind"],
                "line": row["line"],
                "scope": row["scope"],
                "signature": row["signature"],
                "underlying_type": row["underlying_type"],
            }
            for row in rows
        ]
