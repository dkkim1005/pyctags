from __future__ import annotations

from unittest.mock import patch

import pyctags.parser as parser_module

from pyctags.parser import parse_file


def test_parse_function_definitions(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    func_names = {s.name for s in symbols if s.kind == "function"}
    assert "freeFunction" in func_names
    assert "main" in func_names
    assert "compute" in func_names


def test_parse_class_and_struct(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    class_names = {s.name for s in symbols if s.kind == "class"}
    struct_names = {s.name for s in symbols if s.kind == "struct"}
    assert "MyClass" in class_names
    assert "Container" in class_names
    assert "Point" in struct_names


def test_parse_enum(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    enum_names = {s.name for s in symbols if s.kind == "enum"}
    assert "Color" in enum_names


def test_parse_macro(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    macro_names = {s.name for s in symbols if s.kind == "macro"}
    assert "MAX_SIZE" in macro_names
    assert "SQUARE" in macro_names


def test_parse_typedef(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    typedef_names = {s.name for s in symbols if s.kind == "typedef"}
    assert "ulong" in typedef_names


def test_parse_using_aliases(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    typedef_names = {s.name for s in symbols if s.kind == "typedef"}
    assert "PointAlias" in typedef_names
    assert "IntAlias" in typedef_names
    assert "ULongAlias" in typedef_names


def test_underlying_type_typedef(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    ulong_sym = [s for s in symbols if s.name == "ulong"]
    assert len(ulong_sym) == 1
    assert ulong_sym[0].underlying_type == "unsigned long"


def test_underlying_type_using(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    by_name = {s.name: s for s in symbols if s.kind == "typedef"}
    assert by_name["PointAlias"].underlying_type == "Point"
    assert by_name["IntAlias"].underlying_type == "int"
    assert by_name["ULongAlias"].underlying_type == "unsigned long"


def test_parse_namespace(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    ns_names = {s.name for s in symbols if s.kind == "namespace"}
    assert "mylib" in ns_names


def test_parse_calls(sample_cpp: bytes):
    _, calls, _ = parse_file(file_id=1, content=sample_cpp)
    call_names = {c.callee_name for c in calls}
    assert "process" in call_names
    assert "getValue" in call_names
    assert "compute" in call_names
    assert "freeFunction" in call_names


def test_parse_includes(sample_cpp: bytes):
    _, _, includes = parse_file(file_id=1, content=sample_cpp)
    include_paths = {i.included_path for i in includes}
    assert "sample_includes.h" in include_paths
    assert "vector" in include_paths


def test_parse_scope(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    free_func = [s for s in symbols if s.name == "freeFunction"]
    assert len(free_func) >= 1
    assert free_func[0].scope == "mylib"


def test_parse_cuda_global(sample_cu: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cu)
    func_names = {s.name for s in symbols if s.kind == "function"}
    assert "vectorAdd" in func_names
    assert "vectorSquare" in func_names


def test_parse_cuda_device(sample_cu: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cu)
    func_names = {s.name for s in symbols if s.kind == "function"}
    assert "deviceHelper" in func_names


def test_parse_cuda_host(sample_cu: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cu)
    func_names = {s.name for s in symbols if s.kind == "function"}
    assert "launchKernels" in func_names


def test_parse_cuda_kernel_calls(sample_cu: bytes):
    _, calls, _ = parse_file(file_id=1, content=sample_cu)
    call_names = {c.callee_name for c in calls}
    assert "deviceHelper" in call_names
    assert "launchKernels" in call_names


def test_parse_cuda_includes(sample_cu: bytes):
    _, _, includes = parse_file(file_id=1, content=sample_cu)
    include_paths = {i.included_path for i in includes}
    assert "sample_includes.h" in include_paths


def test_line_numbers_are_1_based(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    for s in symbols:
        assert s.line >= 1, f"Symbol {s.name} has line {s.line}, expected >= 1"


def test_variable_extraction(sample_auto_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_auto_cpp)
    var_names = {s.name for s in symbols if s.kind == "variable"}
    assert "engine" in var_names
    assert "cfg" in var_names
    assert "ref" in var_names
    assert "ptr" in var_names
    assert "direct" in var_names
    assert "tmpl" in var_names


def test_auto_underlying_type(sample_auto_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_auto_cpp)
    vars_by_name = {s.name: s for s in symbols if s.kind == "variable"}
    assert vars_by_name["engine"].underlying_type == "auto:call:createEngine"
    assert vars_by_name["cfg"].underlying_type == "auto:call:getConfig"
    assert vars_by_name["ref"].underlying_type == "auto:id:engine"
    assert vars_by_name["direct"].underlying_type == "Engine"


def test_auto_ptr_underlying_type(sample_auto_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_auto_cpp)
    vars_by_name = {s.name: s for s in symbols if s.kind == "variable"}
    assert vars_by_name["ptr"].underlying_type == "auto:id:engine"


def test_auto_template_underlying_type(sample_auto_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_auto_cpp)
    vars_by_name = {s.name: s for s in symbols if s.kind == "variable"}
    assert vars_by_name["tmpl"].underlying_type == "auto:template:Engine"


def test_function_return_type(sample_auto_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_auto_cpp)
    funcs = {s.name: s for s in symbols if s.kind == "function"}
    assert funcs["createEngine"].underlying_type == "Engine*"
    assert funcs["getConfig"].underlying_type == "Config"


def test_function_signature(sample_cpp: bytes):
    symbols, _, _ = parse_file(file_id=1, content=sample_cpp)
    free_func = [s for s in symbols if s.name == "freeFunction" and s.is_definition]
    assert len(free_func) >= 1
    assert free_func[0].signature is not None
    assert "int arg" in free_func[0].signature


def test_queries_are_compiled_once(sample_cpp: bytes):
    parser_module._get_query.cache_clear()
    real_query = parser_module.Query

    with patch.object(parser_module, "Query", wraps=real_query) as query_class:
        parse_file(file_id=1, content=sample_cpp)
        parse_file(file_id=2, content=sample_cpp)

    assert query_class.call_count == 5
    parser_module._get_query.cache_clear()
