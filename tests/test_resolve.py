from __future__ import annotations

from pyctags.db import Database
from pyctags.models import Symbol


def test_resolve_auto_call(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/resolve.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="Engine", kind="class", file_id=fid, line=1, col=0),
        Symbol(name="createEngine", kind="function", file_id=fid, line=3, col=0, underlying_type="Engine*"),
    ])
    tmp_db.conn.commit()

    results = tmp_db.resolve_auto_type("auto:call:createEngine")
    assert len(results) >= 1
    assert any(r["name"] == "Engine" for r in results)


def test_resolve_auto_template(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/resolve.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="Engine", kind="class", file_id=fid, line=1, col=0),
    ])
    tmp_db.conn.commit()

    results = tmp_db.resolve_auto_type("auto:template:Engine")
    assert len(results) >= 1
    assert results[0]["name"] == "Engine"


def test_resolve_auto_id_chain(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/resolve.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="Engine", kind="class", file_id=fid, line=1, col=0),
        Symbol(name="createEngine", kind="function", file_id=fid, line=3, col=0, underlying_type="Engine*"),
        Symbol(name="engine", kind="variable", file_id=fid, line=10, col=0, underlying_type="auto:call:createEngine"),
    ])
    tmp_db.conn.commit()

    results = tmp_db.resolve_auto_type("auto:id:engine")
    assert len(results) >= 1
    assert any(r["name"] == "Engine" for r in results)


def test_resolve_typed_var(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/resolve.cpp", 1000.0)
    tmp_db.insert_symbols([
        Symbol(name="Engine", kind="class", file_id=fid, line=1, col=0),
    ])
    tmp_db.conn.commit()

    results = tmp_db.resolve_auto_type("Engine")
    assert len(results) >= 1
    assert results[0]["name"] == "Engine"


def test_resolve_primitive_stops(tmp_db: Database):
    results = tmp_db.resolve_auto_type("int")
    assert results == []


def test_resolve_depth_limit(tmp_db: Database):
    fid = tmp_db.upsert_file("/test/resolve.cpp", 1000.0)
    # Create circular reference: a -> b -> a
    tmp_db.insert_symbols([
        Symbol(name="a", kind="variable", file_id=fid, line=1, col=0, underlying_type="auto:id:b"),
        Symbol(name="b", kind="variable", file_id=fid, line=2, col=0, underlying_type="auto:id:a"),
    ])
    tmp_db.conn.commit()

    # Should not infinite loop, returns empty due to depth limit
    results = tmp_db.resolve_auto_type("auto:id:a")
    assert isinstance(results, list)
