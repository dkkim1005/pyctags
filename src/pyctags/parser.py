from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import tree_sitter_cuda as ts_cuda
from tree_sitter import Language, Parser, Query, QueryCursor

from pyctags.models import CallRef, IncludeRef, Symbol
from pyctags.queries import (
    CAPTURE_KIND_MAP,
    DECLARATION_CAPTURES,
    QUERY_CALLS,
    QUERY_DEFINITIONS,
    QUERY_INCLUDES,
    QUERY_RETURN_TYPES,
    QUERY_VARIABLES,
)

if TYPE_CHECKING:
    from tree_sitter import Node

CUDA_LANGUAGE = Language(ts_cuda.language())

_parser: Parser | None = None


def get_parser() -> Parser:
    global _parser
    if _parser is None:
        _parser = Parser(CUDA_LANGUAGE)
    return _parser


@lru_cache(maxsize=None)
def _get_query(source: str) -> Query:
    """Compile each Tree-sitter query once for the lifetime of the process."""
    return Query(CUDA_LANGUAGE, source)


def _build_scope(node: Node) -> str | None:
    """Walk ancestors to build a :: delimited scope string."""
    parts: list[str] = []
    current = node.parent
    while current is not None:
        if current.type in ("class_specifier", "struct_specifier", "namespace_definition"):
            name_node = current.child_by_field_name("name")
            if name_node:
                parts.append(name_node.text.decode())
        current = current.parent
    if not parts:
        return None
    parts.reverse()
    return "::".join(parts)


def _extract_signature(node: Node) -> str | None:
    """Extract parameter list text from a function definition/declaration node."""
    # Find function_declarator first, then its parameter_list
    for child in node.children:
        if child.type == "function_declarator":
            params = child.child_by_field_name("parameters")
            if params:
                return params.text.decode()
    # Handle template_declaration wrapping
    for child in node.children:
        sig = _extract_signature(child)
        if sig:
            return sig
    return None


def _extract_underlying_type(node: Node) -> str | None:
    """Extract the underlying type from a typedef or using alias declaration."""
    if node.type not in ("type_definition", "alias_declaration"):
        return None
    type_node = node.child_by_field_name("type")
    if type_node is None:
        return None
    return type_node.text.decode().strip()


def _iter_descendants(node: Node):
    """Iterate all descendants of a node."""
    stack = list(node.children)
    while stack:
        child = stack.pop()
        yield child
        stack.extend(child.children)


def parse_file(
    file_id: int, content: bytes
) -> tuple[list[Symbol], list[CallRef], list[IncludeRef]]:
    """Parse one file and return extracted symbols, calls, and includes."""
    parser = get_parser()
    tree = parser.parse(content)
    root = tree.root_node

    symbols = _extract_symbols(file_id, root, content)
    _annotate_return_types(symbols, root)
    symbols.extend(_extract_variables(file_id, root, content))
    calls = _extract_calls(file_id, root, content)
    includes = _extract_includes(file_id, root, content)

    return symbols, calls, includes


def _extract_symbols(file_id: int, root: Node, content: bytes) -> list[Symbol]:
    query = _get_query(QUERY_DEFINITIONS)
    captures = QueryCursor(query).captures(root)

    symbols: list[Symbol] = []
    seen: set[tuple[str, int, int]] = set()  # (name, line, col) dedup

    for capture_name, nodes in captures.items():
        # We only care about .name captures, not .def captures
        if not capture_name.endswith(".name"):
            continue
        prefix = capture_name.rsplit(".", 1)[0]
        kind = CAPTURE_KIND_MAP.get(prefix)
        if kind is None:
            continue
        is_definition = prefix not in DECLARATION_CAPTURES

        for node in nodes:
            name = node.text.decode()
            line = node.start_point.row + 1  # 1-based
            col = node.start_point.column

            key = (name, line, col)
            if key in seen:
                continue
            seen.add(key)

            # Find the enclosing definition node for scope/signature
            def_node = node.parent
            while def_node and def_node.type not in (
                "function_definition",
                "declaration",
                "class_specifier",
                "struct_specifier",
                "enum_specifier",
                "namespace_definition",
                "type_definition",
                "alias_declaration",
                "preproc_def",
                "preproc_function_def",
                "template_declaration",
            ):
                def_node = def_node.parent

            scope = _build_scope(def_node) if def_node else None
            signature = (
                _extract_signature(def_node)
                if def_node and kind == "function"
                else None
            )
            underlying_type = (
                _extract_underlying_type(def_node)
                if def_node and kind == "typedef"
                else None
            )

            symbols.append(
                Symbol(
                    name=name,
                    kind=kind,
                    file_id=file_id,
                    line=line,
                    col=col,
                    is_definition=is_definition,
                    scope=scope,
                    signature=signature,
                    underlying_type=underlying_type,
                )
            )

    return symbols


def _annotate_return_types(symbols: list[Symbol], root: Node) -> None:
    """Annotate function symbols with their return types."""
    query = _get_query(QUERY_RETURN_TYPES)
    captures = QueryCursor(query).captures(root)

    sym_lookup: dict[tuple[str, int], int] = {}
    for i, s in enumerate(symbols):
        if s.kind == "function":
            sym_lookup[(s.name, s.line)] = i

    for prefix, is_pointer in [("ret", False), ("pret", True), ("qret", False)]:
        types = captures.get(f"{prefix}.type", [])
        names = captures.get(f"{prefix}.name", [])
        for type_node, name_node in zip(types, names):
            name = name_node.text.decode()
            line = name_node.start_point.row + 1
            idx = sym_lookup.get((name, line))
            if idx is not None:
                type_text = type_node.text.decode().strip()
                if is_pointer:
                    type_text += "*"
                symbols[idx].underlying_type = type_text


def _extract_variables(file_id: int, root: Node, content: bytes) -> list[Symbol]:
    """Extract variable declarations including auto-typed variables."""
    query = _get_query(QUERY_VARIABLES)
    captures = QueryCursor(query).captures(root)

    symbols: list[Symbol] = []
    seen: set[tuple[str, int, int]] = set()

    def _add(name_nodes: list, type_fn):
        for i, node in enumerate(name_nodes):
            name = node.text.decode()
            line = node.start_point.row + 1
            col = node.start_point.column
            key = (name, line, col)
            if key in seen:
                continue
            seen.add(key)
            symbols.append(
                Symbol(
                    name=name,
                    kind="variable",
                    file_id=file_id,
                    line=line,
                    col=col,
                    is_definition=True,
                    scope=_build_scope(node),
                    underlying_type=type_fn(i),
                )
            )

    # typed_var: Engine d;
    types = captures.get("typed_var.type", [])
    names = captures.get("typed_var.name", [])
    _add(names, lambda i: types[i].text.decode() if i < len(types) else None)

    # typed_var_init: Engine d = expr;
    types = captures.get("typed_var_init.type", [])
    names = captures.get("typed_var_init.name", [])
    _add(names, lambda i: types[i].text.decode() if i < len(types) else None)

    # auto_call: auto x = func();
    funcs = captures.get("auto_call.rhs_func", [])
    names = captures.get("auto_call.name", [])
    _add(names, lambda i: f"auto:call:{funcs[i].text.decode()}" if i < len(funcs) else None)

    # auto_qcall: auto x = ns::func();
    funcs = captures.get("auto_qcall.rhs_func", [])
    names = captures.get("auto_qcall.name", [])
    _add(names, lambda i: f"auto:call:{funcs[i].text.decode()}" if i < len(funcs) else None)

    # auto_tcall: auto x = ns::make_unique<MyClass>();
    tmpl = captures.get("auto_tcall.template_type", [])
    names = captures.get("auto_tcall.name", [])
    _add(names, lambda i: f"auto:template:{tmpl[i].text.decode()}" if i < len(tmpl) else None)

    # auto_ref: auto& ref = expr;
    rhs = captures.get("auto_ref.rhs_id", [])
    names = captures.get("auto_ref.name", [])
    _add(names, lambda i: f"auto:id:{rhs[i].text.decode()}" if i < len(rhs) else None)

    # auto_ref_call: auto& ref = func();
    funcs = captures.get("auto_ref_call.rhs_func", [])
    names = captures.get("auto_ref_call.name", [])
    _add(names, lambda i: f"auto:call:{funcs[i].text.decode()}" if i < len(funcs) else None)

    # auto_ptr: auto* ptr = &expr; (walk AST for RHS)
    names = captures.get("auto_ptr.name", [])
    def _ptr_type(i):
        node = names[i]
        ptr_decl = node.parent
        if ptr_decl and ptr_decl.type == "pointer_declarator":
            init_decl = ptr_decl.parent
            if init_decl and init_decl.type == "init_declarator":
                value = init_decl.child_by_field_name("value")
                if value and value.type == "pointer_expression":
                    arg = value.child_by_field_name("argument")
                    if arg and arg.type == "identifier":
                        return f"auto:id:{arg.text.decode()}"
                elif value and value.type == "call_expression":
                    func = value.child_by_field_name("function")
                    if func and func.type == "identifier":
                        return f"auto:call:{func.text.decode()}"
        return None
    _add(names, _ptr_type)

    # auto_id: auto x = other_var;
    rhs = captures.get("auto_id.rhs_id", [])
    names = captures.get("auto_id.name", [])
    _add(names, lambda i: f"auto:id:{rhs[i].text.decode()}" if i < len(rhs) else None)

    return symbols


def _extract_calls(file_id: int, root: Node, content: bytes) -> list[CallRef]:
    query = _get_query(QUERY_CALLS)
    captures = QueryCursor(query).captures(root)

    calls: list[CallRef] = []
    seen: set[tuple[str, int]] = set()

    for capture_name, nodes in captures.items():
        if not capture_name.endswith(".name"):
            continue
        for node in nodes:
            name = node.text.decode()
            line = node.start_point.row + 1
            key = (name, line)
            if key in seen:
                continue
            seen.add(key)
            calls.append(CallRef(caller_file_id=file_id, caller_line=line, callee_name=name))

    return calls


def _extract_includes(file_id: int, root: Node, content: bytes) -> list[IncludeRef]:
    query = _get_query(QUERY_INCLUDES)
    captures = QueryCursor(query).captures(root)

    includes: list[IncludeRef] = []

    for capture_name, nodes in captures.items():
        if not capture_name.endswith(".path"):
            continue
        for node in nodes:
            path_text = node.text.decode().strip('"').strip("<").strip(">")
            line = node.start_point.row + 1
            includes.append(IncludeRef(file_id=file_id, included_path=path_text, line=line))

    return includes
