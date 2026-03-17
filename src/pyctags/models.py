from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FileRecord:
    path: str
    mtime: float
    id: int | None = None


@dataclass
class Symbol:
    name: str
    kind: str  # "function", "class", "struct", "enum", "macro", "typedef", "namespace", "variable"
    file_id: int
    line: int  # 1-based
    col: int  # 0-based
    is_definition: bool = True
    scope: str | None = None
    signature: str | None = None
    underlying_type: str | None = None
    id: int | None = None


@dataclass
class CallRef:
    caller_file_id: int
    caller_line: int
    callee_name: str


@dataclass
class IncludeRef:
    file_id: int
    included_path: str
    line: int
