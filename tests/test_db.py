from __future__ import annotations

from pyctags.db import Database
from pyctags.models import CallRef, IncludeRef, Symbol


def test_create_tables(tmp_db: Database):
    # Tables already created by fixture; verify they exist
    tables = tmp_db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = {t["name"] for t in tables}
    assert "files" in table_names
    assert "symbols" in table_names
    assert "calls" in table_names
    assert "includes" in table_names


def test_upsert_and_lookup(tmp_db: Database):
    file_id = tmp_db.upsert_file("/test/foo.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="myFunc", kind="function", file_id=file_id, line=10, col=0, is_definition=True),
        Symbol(name="myFunc", kind="function", file_id=file_id, line=5, col=0, is_definition=False),
    ])
    tmp_db.conn.commit()

    results = tmp_db.lookup_symbol("myFunc")
    assert len(results) == 2
    # Definitions should come first
    assert results[0]["cmd"] == "10"


def test_cascade_delete(tmp_db: Database):
    file_id = tmp_db.upsert_file("/test/bar.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="barFunc", kind="function", file_id=file_id, line=1, col=0),
    ])
    tmp_db.insert_calls([
        CallRef(caller_file_id=file_id, caller_line=5, callee_name="other"),
    ])
    tmp_db.insert_includes([
        IncludeRef(file_id=file_id, included_path="bar.h", line=1),
    ])
    tmp_db.conn.commit()

    tmp_db.delete_file(file_id)
    assert tmp_db.lookup_symbol("barFunc") == []
    assert tmp_db.find_callers("other") == []
    assert tmp_db.find_includers("bar.h") == []


def test_find_callers(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/caller.cpp", 1000.0)
    tmp_db.insert_calls([
        CallRef(caller_file_id=fid, caller_line=10, callee_name="targetFunc"),
        CallRef(caller_file_id=fid, caller_line=20, callee_name="targetFunc"),
    ])
    tmp_db.conn.commit()

    results = tmp_db.find_callers("targetFunc")
    assert len(results) == 2
    assert results[0]["lnum"] == 10
    assert results[1]["lnum"] == 20


def test_find_includers(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/main.cpp", 1000.0)
    tmp_db.insert_includes([
        IncludeRef(file_id=fid, included_path="myheader.h", line=1),
    ])
    tmp_db.conn.commit()

    results = tmp_db.find_includers("myheader.h")
    assert len(results) == 1
    assert results[0]["filename"] == "/test/main.cpp"


def test_find_symbols_in_file(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/syms.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="A", kind="class", file_id=fid, line=1, col=0),
        Symbol(name="B", kind="function", file_id=fid, line=10, col=0),
    ])
    tmp_db.conn.commit()

    results = tmp_db.find_symbols_in_file("/test/syms.cpp")
    assert len(results) == 2
    assert results[0]["name"] == "A"
    assert results[1]["name"] == "B"


def test_lookup_with_kind_filter(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/kinds.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="Foo", kind="class", file_id=fid, line=1, col=0),
        Symbol(name="Foo", kind="function", file_id=fid, line=10, col=0),
    ])
    tmp_db.conn.commit()

    results = tmp_db.lookup_symbol("Foo", kinds=["class"])
    assert len(results) == 1
    assert results[0]["kind"] == "c"


def test_underlying_type_roundtrip(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/alias.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="MyAlias", kind="typedef", file_id=fid, line=5, col=0, underlying_type="int"),
        Symbol(name="NoAlias", kind="typedef", file_id=fid, line=6, col=0),
    ])
    tmp_db.conn.commit()

    results = tmp_db.lookup_symbol("MyAlias")
    assert len(results) == 1
    assert results[0]["underlying_type"] == "int"

    results = tmp_db.lookup_symbol("NoAlias")
    assert len(results) == 1
    assert results[0]["underlying_type"] is None


def test_find_header(tmp_db: Database):
    tmp_db.upsert_file("/project/include/mylib/utils.h", 1000.0)
    tmp_db.upsert_file("/project/src/utils.h", 1000.0)
    tmp_db.upsert_file("/project/src/main.cpp", 1000.0)

    # Basename match returns both .h files
    results = tmp_db.find_header("utils.h")
    assert len(results) == 2
    assert all(r["cmd"] == "1" for r in results)
    filenames = [r["filename"] for r in results]
    assert "/project/include/mylib/utils.h" in filenames
    assert "/project/src/utils.h" in filenames

    # Path suffix match narrows results
    results = tmp_db.find_header("mylib/utils.h")
    assert len(results) == 1
    assert results[0]["filename"] == "/project/include/mylib/utils.h"

    # No match returns empty list
    results = tmp_db.find_header("nonexistent.h")
    assert results == []


def test_underlying_type_in_file_symbols(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/alias2.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="ULong", kind="typedef", file_id=fid, line=3, col=0, underlying_type="unsigned long"),
    ])
    tmp_db.conn.commit()

    results = tmp_db.find_symbols_in_file("/test/alias2.cpp")
    assert len(results) == 1
    assert results[0]["underlying_type"] == "unsigned long"
