# NOVA Development Status

_Last updated: 2026-12-18 · version 0.2.0_

Read this first when resuming work. It records what exists, what was verified,
and what comes next.

## Environment (first session)

macOS 26.7 on arm64 · Python 3.15.3 (`/usr/local/bin/python3`) · VS Code
installed (`code` CLI not on PATH) · no Node.js · no pytest (the suite uses
stdlib `unittest`).

## Feature status

Legend: ✅ implemented and tested · 🧪 experimental · 📋 planned

| Area | Status | Notes |
|---|---|---|
| Lexer (indentation, positions, errors) | ✅ | `nova/lexer.py` |
| Parser + AST | ✅ | grammar in `docs/language-reference.md` |
| Semantic analysis | ✅ | names, scopes, arity, imports, literal/annotation mismatches |
| Interpreter | ✅ | block scope, closures, hoisting, recursion limit 1000 |
| Types: Int Float String Bool Null List Map Function | ✅ | strong, dynamic |
| Type annotations | ✅ runtime-checked | **not** static typing |
| Diagnostics with hints, caret, stack traces | ✅ | |
| Imports: stdlib + local `.nova` files | ✅ | cycles detected |
| Stdlib: math strings lists json time filesystem collections | ✅ | see `docs/standard-library.md` |
| CLI: run check format repl tokens ast version help | ✅ | |
| VS Code extension | 🧪 | packaged as `editor/nova-lang-0.2.1.vsix` (by `editor/package_vsix.py`, no Node needed); installed in VS Code 1.149 and **NOVA: Run File** ran `examples/hello.nova` in the integrated terminal ("Welcome to NOVA"). 0.2.1 adds a NOVA icon in the Activity Bar with a NOVA panel (run/check/format, workspace .nova files, REPL, version, book and docs); its tree code was run against a mock VS Code API, and 0.2.1 is installed in VS Code, but the panel has not yet been looked at in a reloaded window. Not on the Marketplace. Diagnostics and Format Document not yet checked by hand in a live window |
| Formatter (`nova format`) | ✅ | self-verifying; does not wrap long lines yet |
| `try`/`catch` in NOVA, string interpolation | 📋 | |
| Static typing, generics, traits, enums, pattern matching (NOVA PRO) | 📋 | |
| Bytecode compiler + VM | 📋 | |
| Native compiler / LLVM | 📋 | only after the spec and interpreter are stable |
| Package manager | 📋 | no registry exists; nothing is installable |
| Filesystem sandbox / permissions | 📋 | today: explicit `import filesystem` only |

## Verification log

- `python3 -m unittest discover -s tests` → **182 tests, all passing** (0.2.0; was 145 in 0.1.0) (lexer,
  parser, semantic analysis, interpreter, functions, stdlib, imports, errors,
  CLI/REPL as subprocesses, launcher, VS Code extension files, every ```nova
  block in the docs).
- `./bin/nova run examples/hello.nova` → `Welcome to NOVA` / `Program executed successfully.`
- All programs in `examples/` run cleanly.
- `extension.js` syntax-checked with VS Code's bundled Electron runtime; all
  extension JSON validated; grammar regexes compile.

## Performance baseline

`python3 benchmarks/run.py` (best of 5, including process start-up):

| Benchmark | NOVA 0.1 (tree-walker) | CPython 3.15 | Ratio |
|---|---|---|---|
| `fib(22)` recursive | 0.132 s | 0.012 s | 11.4× slower |
| 200k-iteration loop | 0.188 s | 0.018 s | 10.5× slower |

Measured 2026-12-18 on macOS 26.7 arm64. NOVA is an interpreter running
_on top of_ CPython, so it is expected to be slower. The bytecode VM (phase 7)
should be judged against these numbers.

## Known limitations

- Strings are single-line; no string interpolation yet.
- No way to catch errors inside NOVA code.
- No classes/records; maps are the only structured data.
- `.` member access works on modules only.
- REPL: a failed statement may leave its declared names visible to later checks.
- `ask()` returns `null` at end of input.
- The VS Code extension isn't published on the Marketplace; install the
  `.vsix` from the repository.

## Next milestones

1. **Phase 5 finish**: check diagnostics and Format Document by hand in a live
   VS Code (Run File is done); long-line wrapping in the formatter; Marketplace
   publishing (needs a publisher account).
2. Error handling in NOVA (`try`/`catch` or a result type), string interpolation.
3. Records/structs.
4. **Phase 7**: bytecode instruction set → compiler from the existing AST →
   stack VM; run the whole test suite against both backends to keep semantics identical.
