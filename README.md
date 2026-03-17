# pyctags

A Python-based symbol search engine for C++ and CUDA that replaces ctags and cscope.
Uses [tree-sitter](https://tree-sitter.github.io/) for parsing and SQLite for storage.

## Features

- **C++17/20 and CUDA** — parses functions, classes, structs, enums, namespaces, typedefs, macros, templates, `__global__`/`__device__` kernels
- **Variable & `auto` type inference** — indexes variable declarations, resolves `auto` types through call chains and template arguments to jump directly to type definitions
- **Tag navigation** — `Ctrl-]`, `g]`, `Ctrl-t` work via Vim's `tagfunc`, with automatic `auto` resolution
- **Cscope parity** — find callers of a function, find files including a header
- **Incremental indexing** — only re-indexes changed files
- **Fast lookups** — SQLite indexed queries, sub-100ms response

## Installation

Requires Python >= 3.10.

### Neovim (lazy.nvim) — recommended

The `build` step automatically creates a private virtualenv and installs the Python backend:

```lua
{
  "dkkim1005/pyctags",
  build = "bash install.sh",
  opts = {},
}
```

That's it — no separate `pip install` needed.

To reinstall or update the Python backend later, run `:PycTagsInstall` inside Neovim.

Run `:checkhealth pyctags` to verify the installation.

### Manual / standalone CLI

If you prefer to manage the Python environment yourself:

```bash
pip install pyctags
```

Or from source:

```bash
git clone https://github.com/dkkim1005/pyctags.git
cd pyctags
pip install -e .
```

Then point the plugin to your Python:

```lua
{ "dkkim1005/pyctags", opts = { python = "/path/to/python3" } }
```

## Quick start

```bash
# Index your project
pyctags index

# Look up a symbol
pyctags lookup MyClass --json

# Look up with auto type resolution
pyctags lookup engine --resolve --json

# Resolve a variable to its type definition
pyctags resolve engine --json

# Find callers
pyctags callers processData --json

# Find files including a header
pyctags includers my_header.h --json
```

In Vim/Neovim, run `:PycTagsIndex` then use `Ctrl-]` on any symbol.

## Commands

| Command | Description |
|---|---|
| `:PycTagsInstall` | Install/update the Python backend into a bundled venv |
| `:PycTagsIndex` | Index or re-index the current project |
| `:PycTagsCallers {name}` | Find call sites of a function |
| `:PycTagsIncluders {header}` | Find files that `#include` a header |
| `:PycTagsSymbols {file}` | List all symbols in a file |
| `:PycTagsResolve` | Resolve word under cursor to its type definition |

Results with multiple matches open in a centered floating window. Single matches jump directly.

### Picker keybindings

| Key | Action |
|---|---|
| `j` / `k` | Move up / down |
| `<C-f>` / `<C-b>` | Page scroll |
| `<C-d>` / `<C-u>` | Half-page scroll |
| `<CR>` | Select and jump |
| `<Esc>` / `q` | Close |

## Keybindings

Built-in (via `tagfunc`):

| Key | Action |
|---|---|
| `Ctrl-]` | Jump to definition |
| `Ctrl-t` | Jump back |
| `g]` | List all matching definitions |

Plugin mappings:

| Key | Action |
|---|---|
| `<leader>pc` | Find callers of word under cursor |
| `<leader>pi` | Find includers of word under cursor |
| `<leader>pr` | Resolve word under cursor to its type definition |

## CLI

```
pyctags index [--root DIR] [--dir DIR] [--force]  Index/re-index a project
pyctags lookup <name> [--kind KIND] [--resolve] [--json]  Find symbols by name
pyctags resolve <name> [--file FILE] [--json]             Resolve a symbol to its type definition
pyctags callers <name> [--json]                           Find call sites of a function
pyctags includers <header> [--json]                       Find files including a header
pyctags symbols <file> [--json]                           List symbols in a file
```

## Configuration

Create a `.pyctags.json` in your project root:

```json
{
  "extensions": [".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hxx", ".cu", ".cuh"],
  "exclude": ["build", ".git", "third_party"],
  "db_name": ".pyctags.db"
}
```

### Mono-repo support

Use `--dir` to restrict indexing to a subdirectory. The database stays at the project root, and files outside the specified directory are preserved across runs.

```bash
# Index only the module_a subdirectory
pyctags index --dir src/module_a

# Combine with --root for explicit root
pyctags index --root /path/to/monorepo --dir /path/to/monorepo/src/module_a
```

### `.symbolignore`

Create a `.symbolignore` file in your project root for gitignore-style exclusion patterns. This is applied in addition to the `exclude` list in `.pyctags.json`.

```gitignore
# Directories
build/
external/

# Generated files
*.generated.cpp
*.pb.cc

# Specific paths
vendor/boost/*
```

- Lines starting with `#` are comments
- Patterns ending with `/` match directories only
- Other patterns match against file names, directory names, and full relative paths
- Uses `fnmatch` glob syntax (`*`, `?`, `[seq]`)

Neovim plugin options:

```lua
{
  "dkkim1005/pyctags",
  build = "bash install.sh",
  opts = {
    python = nil,  -- auto-detected (bundled .venv → system python3); set to override
  },
}
```

## Auto type resolution

pyctags can infer the type of `auto` variables and navigate directly to their type definitions. Supported patterns:

| Pattern | Resolution |
|---|---|
| `auto x = createEngine();` | Follows function return type to its class/struct |
| `auto x = ns::func();` | Qualified function calls |
| `auto x = std::make_unique<MyClass>();` | Extracts template type argument |
| `auto& ref = other_var;` | Follows variable chain |
| `auto* ptr = &other_var;` | Follows pointer target |
| `Engine x;` | Direct type lookup |

When you `Ctrl-]` on a variable, the `--resolve` flag (enabled by default in the Vim plugin) follows the type chain and returns both the variable declaration and the resolved type definition.

Use `pyctags resolve <name>` or `:PycTagsResolve` in Vim to explicitly resolve a symbol to its type definition.

### Limitations

- Complex expressions (`auto x = a + b`) — no meaningful type to resolve
- `decltype(expr)` — requires full expression analysis
- Lambda return types
- Template deduction beyond the first template argument
- Cross-translation-unit overload resolution
- If resolution fails, navigation falls back to the variable declaration line

## How it works

1. **Indexer** walks your project, parses each C++/CUDA file with tree-sitter-cuda
2. Extracted symbols (including variables and function return types), call references, and include directives are stored in `.pyctags.db` (SQLite)
3. The Vim plugin sets `tagfunc` to query the database via the `pyctags` CLI, with `--resolve` for automatic `auto` type inference
4. Standard tag navigation (`Ctrl-]`, `g]`, `Ctrl-t`) works seamlessly — Vim manages the tag stack automatically

## License

MIT
