# Changelog

## VS Code extension 0.2.1 — 2026-12-18

### Added
- NOVA icon in the Activity Bar. It opens a NOVA panel with Run, Check and
  Format for the current file, every `.nova` file in the workspace, New file,
  REPL, the installed NOVA version, and links to the book and docs.
- `.nova` files get a NOVA file icon in file-icon themes that show language
  icons.
- New commands: NOVA: Format File, NOVA: New File, NOVA: Open REPL,
  NOVA: Read the Book.

## 0.2.0 — 2026-12-18

### Added
- VS Code extension packaged as a `.vsix`, built by
  `editor/package_vsix.py` (plain Python, no Node or vsce). The extension now
  has an icon, a README and repository links.
- `nova format`: formats files and folders in place, `--check` for CI,
  `--stdout`, and `-` for standard input. Keeps every comment and literal
  spelling. Re-parses its own output and refuses to write if the syntax tree or
  comments would change. Style described in `docs/formatting.md`.
- VS Code: **Format Document** / format-on-save through `nova format -`.
- The lexer records comments; the AST records grouping parentheses and the
  lines of closing brackets (needed by the formatter; no effect on running code).

### Changed
- `examples/functions.nova` and `benchmarks/fib.nova` reformatted.

## 0.1.0 — 2026-12-18

First working version.

### Added
- Indentation-aware lexer with line/column tracking and friendly lexical errors.
- Recursive-descent parser and AST for: `let`/`const` (with optional type
  annotations), assignment and compound assignment, functions (with optional
  parameter/return annotations), `when`/`otherwise when`/`otherwise`, `while`,
  `repeat`, `for … in`, `break`, `continue`, `pass`, `return`, `import … as`,
  lists, maps, indexing, calls, module member access, all operators.
- Semantic analyzer: undefined names with suggestions, duplicate declarations,
  constants, undeclared assignment, argument counts, misplaced
  `return`/`break`/`continue`, imports, type names, literal/annotation mismatches.
- Tree-walking interpreter: strong typing, block scoping, closures, hoisted
  functions, recursion limit with NOVA stack traces, runtime-checked annotations.
- Standard library: core builtins; `math`, `strings`, `lists`, `filesystem`,
  `json`, `time` (Python); `collections` (written in NOVA). Local `.nova` modules.
- CLI: `run`, `check` (`--json`), `repl`, `tokens`, `ast`, `version`, `help`.
- VS Code extension: highlighting, language configuration, snippets,
  completion, diagnostics via `nova check --json`, Run File command.
- Test suite (unittest), examples, documentation.
