 1. Project Objective
Develop a high-performance symbol search engine tailored for C++ and CUDA that replicates and enhances the combined functionality of ctags and cscope. The system must provide deep code navigation within Vim, using a Python-based backend for symbol extraction.

2. System Architecture
The tool consists of two primary components:

The Indexer (Python): A script that parses source code, identifies symbols (classes, functions, variables, macros), and persists them into a structured symbol table (e.g., JSON or SQLite).

The Frontend (Vim Plugin): A Vim interface that consumes the symbol table and overrides default tag behavior to provide a seamless navigation experience.

3. Core Functional Requirements
A. Python Indexer
Deep Parsing: Support for C++17/20 and CUDA kernels (__global__, __device__, etc.).

Symbol Table Generation: Recursively explore directory structures and generate a comprehensive symbol database.

Incremental Updates: (Optional/Recommended) Ability to update the table only for changed files to save time.

B. Vim Integration
Seamless Keymaps: Implement standard Vim tag navigation shortcuts:

Ctrl-] : Jump to definition.

Ctrl-t : Jump back in the tag stack.

g]: View multiple symbol definitions.

Cscope Parity: Support finding "symbols calling this function" or "files including this header."

Override Logic: The plugin must intercept standard ctags calls and redirect them to use the custom Python symbol table.

4. Technical Constraints
Implementation Language: 100% Python for the logic backend.

Integration: Must be compatible with modern Vim/NeoVim plugin architectures.

Performance: Symbol lookup must feel instantaneous (under 100ms) once the table is built.
