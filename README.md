# NOVA

NOVA is a general-purpose programming language that aims to read like plain
English, catch mistakes before your program runs, and explain errors clearly.

```nova
let name = "NOVA"

function greet(person):
    show("Welcome to " + person)

greet(name)
```

```
$ nova run examples/hello.nova
Welcome to NOVA
Program executed successfully.
```

> **Status: v0.2, early.** NOVA currently runs on a tree-walking interpreter
> written in Python. It is not fast yet, and no performance claims are made.
> See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for what's implemented,
> experimental and planned.

## Quick start

Requires Python 3.10+ and nothing else.

```bash
cd NOVA
./bin/nova run examples/hello.nova      # Windows: bin\nova.cmd run examples\hello.nova
./bin/nova repl
python3 -m unittest discover -s tests   # run the test suite
```

See [docs/installation.md](docs/installation.md) to put `nova` on your PATH and set up VS Code.
For editor support, install the extension with `code --install-extension editor/nova-lang-0.2.1.vsix`.

## Language at a glance

```nova
let age = 20                     # variable
const language = "NOVA"          # constant
let price: Float = 99.5          # annotation, checked at run time

when age >= 18:
    show("Adult")
otherwise:
    show("Minor")

repeat 2:
    show(language)

let numbers = [10, 20, 30]
for n in numbers:
    show(n)

let student = {"name": "Alex", "age": 20}
show(student["name"])

import math
show(math.sqrt(16))
```

Key design choices:

- **Strongly typed.** No silent conversions: `"Age: " + 20` is a type error
  that tells you to use `to_text(20)`. Conditions must be `true`/`false`.
- **Checked before it runs.** `nova run` first analyzes the whole program and
  reports every undefined name, misplaced `return`, wrong argument count, etc.
- **Readable errors** with file, line, column, the source line, a caret, a
  hint ("Did you mean 'username'?") and a NOVA stack trace. A Python traceback
  is never part of normal output.
- **Block scoping** with `let`/`const`, no implicit globals.

## Commands

| Command | What it does |
|---|---|
| `nova run file.nova [--quiet]` | Check, then run a program |
| `nova check file.nova [--json]` | Report problems without running |
| `nova format files-or-folders [--check]` | Reformat code in the standard style (keeps comments) |
| `nova repl` | Interactive shell |
| `nova tokens file.nova` | Show the lexer's tokens |
| `nova ast file.nova` | Show the syntax tree as JSON |
| `nova version`, `nova help` | |

Planned, not yet available: `build`, `test`, `install`, `create`, `doc`.

## Repository layout

```
nova/                 the implementation
  tokens.py lexer.py  source text -> tokens (indentation-aware)
  ast_nodes.py        syntax tree node types
  parser.py           tokens -> AST (recursive descent)
  semantic.py         checks before running (scopes, names, arity, imports)
  formatter.py        nova format (re-parses its output to prove nothing changed)
  interpreter.py      tree-walking evaluator
  environment.py      scopes at run time
  runtime.py          value model, equality, display, type checks
  builtins.py         core functions (show, ask, length, ...)
  modules.py          import resolution
  errors.py           diagnostics and rendering
  stdlib/             math, strings, lists, filesystem, json, time (Python)
                      collections.nova (written in NOVA)
  cli/                the nova command and the REPL
tests/                unittest suite (no third-party packages)
examples/             runnable sample programs
editor/vscode-extension/   VS Code language support (package_vsix.py builds the .vsix)
docs/                 reference, standard library, tutorials, installation
bin/                  nova (macOS/Linux) and nova.cmd (Windows) launchers
```

## Documentation

- [Learn NOVA (tutorial)](docs/tutorials.md)
- [Language reference / specification](docs/language-reference.md)
- [Standard library](docs/standard-library.md)
- [Installation & VS Code](docs/installation.md)
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

MIT, see [LICENSE](LICENSE).
