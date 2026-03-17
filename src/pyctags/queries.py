QUERY_DEFINITIONS = """
; Function definitions
(function_definition
  declarator: (function_declarator
    declarator: (identifier) @func.name)) @func.def

; Function definitions with qualified name (e.g. MyClass::method)
(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier
      name: (identifier) @qfunc.name))) @qfunc.def

; Function declarations (forward declarations, extern)
(declaration
  declarator: (function_declarator
    declarator: (identifier) @funcdecl.name)) @funcdecl.def

; Class definitions
(class_specifier
  name: (type_identifier) @class.name
  body: (field_declaration_list)) @class.def

; Struct definitions
(struct_specifier
  name: (type_identifier) @struct.name
  body: (field_declaration_list)) @struct.def

; Enum definitions
(enum_specifier
  name: (type_identifier) @enum.name) @enum.def

; Namespace definitions
(namespace_definition
  name: (namespace_identifier) @ns.name) @ns.def

; Typedef
(type_definition
  declarator: (type_identifier) @typedef.name) @typedef.def

; Using type alias (using X = Type;)
(alias_declaration
  name: (type_identifier) @using.name) @using.def

; Macro definitions
(preproc_def
  name: (identifier) @macro.name) @macro.def

; Function-like macro definitions
(preproc_function_def
  name: (identifier) @macrofn.name) @macrofn.def

; Template class
(template_declaration
  (class_specifier
    name: (type_identifier) @tclass.name)) @tclass.def

; Template function
(template_declaration
  (function_definition
    declarator: (function_declarator
      declarator: (identifier) @tfunc.name))) @tfunc.def

; Function definitions with pointer return type
(function_definition
  declarator: (pointer_declarator
    declarator: (function_declarator
      declarator: (identifier) @pfunc.name))) @pfunc.def
"""

QUERY_CALLS = """
; Direct function calls
(call_expression
  function: (identifier) @call.name) @call.expr

; Qualified function calls (e.g. ns::func())
(call_expression
  function: (qualified_identifier
    name: (identifier) @qcall.name)) @qcall.expr

; Member function calls (e.g. obj.method())
(call_expression
  function: (field_expression
    field: (field_identifier) @mcall.name)) @mcall.expr
"""

QUERY_INCLUDES = """
(preproc_include
  path: (string_literal) @inc.path) @inc.dir

(preproc_include
  path: (system_lib_string) @inc.path) @inc.dir
"""

QUERY_VARIABLES = """
; Typed variable without initializer: Engine d;
(declaration
  type: (type_identifier) @typed_var.type
  declarator: (identifier) @typed_var.name)

; Typed variable with initializer: Engine d = expr;
(declaration
  type: (type_identifier) @typed_var_init.type
  declarator: (init_declarator
    declarator: (identifier) @typed_var_init.name))

; auto x = func();
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (identifier) @auto_call.name
    value: (call_expression
      function: (identifier) @auto_call.rhs_func)))

; auto x = ns::func();
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (identifier) @auto_qcall.name
    value: (call_expression
      function: (qualified_identifier
        name: (identifier) @auto_qcall.rhs_func))))

; auto x = ns::make_unique<MyClass>();
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (identifier) @auto_tcall.name
    value: (call_expression
      function: (qualified_identifier
        name: (template_function
          arguments: (template_argument_list
            (type_descriptor
              type: (type_identifier) @auto_tcall.template_type)))))))

; auto& ref = expr;  (where expr is an identifier)
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (reference_declarator (identifier) @auto_ref.name)
    value: (identifier) @auto_ref.rhs_id))

; auto& ref = func();
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (reference_declarator (identifier) @auto_ref_call.name)
    value: (call_expression
      function: (identifier) @auto_ref_call.rhs_func)))

; auto* ptr = &expr;
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (pointer_declarator
      declarator: (identifier) @auto_ptr.name)))

; auto x = other_var;  (RHS is plain identifier)
(declaration
  type: (placeholder_type_specifier)
  declarator: (init_declarator
    declarator: (identifier) @auto_id.name
    value: (identifier) @auto_id.rhs_id))
"""

QUERY_RETURN_TYPES = """
; Regular function: int func() {}
(function_definition
  type: (_) @ret.type
  declarator: (function_declarator
    declarator: (identifier) @ret.name))

; Pointer return: Engine* func() {}
(function_definition
  type: (_) @pret.type
  declarator: (pointer_declarator
    declarator: (function_declarator
      declarator: (identifier) @pret.name)))

; Qualified function: RetType Class::method() {}
(function_definition
  type: (_) @qret.type
  declarator: (function_declarator
    declarator: (qualified_identifier
      name: (identifier) @qret.name)))
"""

# Map from capture name prefix to symbol kind
CAPTURE_KIND_MAP = {
    "func": "function",
    "qfunc": "function",
    "funcdecl": "function",
    "class": "class",
    "struct": "struct",
    "enum": "enum",
    "ns": "namespace",
    "typedef": "typedef",
    "macro": "macro",
    "macrofn": "macro",
    "tclass": "class",
    "tfunc": "function",
    "using": "typedef",
    "pfunc": "function",
    # Variable captures
    "typed_var": "variable",
    "typed_var_init": "variable",
    "auto_call": "variable",
    "auto_qcall": "variable",
    "auto_tcall": "variable",
    "auto_ref": "variable",
    "auto_ref_call": "variable",
    "auto_ptr": "variable",
    "auto_id": "variable",
}

# Capture prefixes that represent declarations (not definitions)
DECLARATION_CAPTURES = {"funcdecl"}
