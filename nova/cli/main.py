"""Entry point for the `nova` command."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .. import __version__
from ..errors import NovaError
from ..interpreter import Interpreter
from ..lexer import tokenize
from ..parser import parse
from ..semantic import Analyzer

HELP = f"""NOVA {__version__} - a readable, strongly typed programming language

Usage:
  nova run <file.nova> [--quiet]   Check and run a program
  nova check <file.nova> [--json]  Report errors without running
  nova format <paths...> [--check] Reformat files in place (folders: all .nova files)
  nova format -                    Format standard input to standard output
  nova repl                        Start the interactive shell
  nova tokens <file.nova>          Print the tokens the lexer produces
  nova ast <file.nova>             Print the syntax tree as JSON
  nova version                     Show the version
  nova help                        Show this help

Planned (not available yet): build, test, install, create, doc
"""

EXIT_OK, EXIT_ERROR, EXIT_USAGE = 0, 1, 2


def _read(path_text: str):
    path = Path(path_text)
    if path.suffix != ".nova":
        print(f"Error: '{path_text}' is not a .nova file", file=sys.stderr)
        return None
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"Error: file '{path_text}' not found", file=sys.stderr)
    except OSError as e:
        print(f"Error: cannot read '{path_text}': {e.strerror}", file=sys.stderr)
    except UnicodeDecodeError:
        print(f"Error: '{path_text}' is not UTF-8 text", file=sys.stderr)
    return None


def _report(errors, source):
    for i, e in enumerate(errors):
        if i:
            print(file=sys.stderr)
        print(e.render(source), file=sys.stderr)


def cmd_run(args) -> int:
    quiet = "--quiet" in args
    files = [a for a in args if not a.startswith("--")]
    if len(files) != 1:
        print("Usage: nova run <file.nova> [--quiet]", file=sys.stderr)
        return EXIT_USAGE
    source = _read(files[0])
    if source is None:
        return EXIT_ERROR
    try:
        program = parse(source, files[0])
        errors = Analyzer(files[0]).analyze(program)
        if errors:
            _report(errors, source)
            return EXIT_ERROR
        Interpreter(files[0]).run(program)
    except NovaError as e:
        sys.stdout.flush()
        same_file = e.file in (None, files[0])
        _report([e], source if same_file else None)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\nProgram interrupted.", file=sys.stderr)
        return 130
    sys.stdout.flush()
    if not quiet:
        print("Program executed successfully.", file=sys.stderr)
    return EXIT_OK


def cmd_check(args) -> int:
    as_json = "--json" in args
    files = [a for a in args if not a.startswith("--")]
    if len(files) != 1:
        print("Usage: nova check <file.nova> [--json]", file=sys.stderr)
        return EXIT_USAGE
    source = _read(files[0])
    if source is None:
        return EXIT_ERROR
    try:
        errors = Analyzer(files[0]).analyze(parse(source, files[0]))
    except NovaError as e:
        errors = [e]
    if as_json:
        print(json.dumps({"file": files[0], "errors": [e.to_dict() for e in errors]}, indent=2))
    elif errors:
        _report(errors, source)
    else:
        print(f"No problems found in {files[0]}.")
    return EXIT_ERROR if errors else EXIT_OK


def _nova_files(paths):
    for text in paths:
        path = Path(text)
        if path.is_dir():
            yield from sorted(p for p in path.rglob("*.nova") if not any(
                part.startswith(".") for part in p.relative_to(path).parts))
        else:
            yield path


def cmd_format(args) -> int:
    from ..formatter import format_source
    check = "--check" in args
    to_stdout = "--stdout" in args
    paths = [a for a in args if not a.startswith("--")]
    if paths == ["-"]:
        source = sys.stdin.read()
        try:
            sys.stdout.write(format_source(source, "<stdin>"))
        except NovaError as e:
            _report([e], source)
            return EXIT_ERROR
        return EXIT_OK
    if not paths:
        print("Usage: nova format <file.nova | folder>... [--check] [--stdout]", file=sys.stderr)
        return EXIT_USAGE
    failed = changed = 0
    for path in _nova_files(paths):
        source = _read(str(path))
        if source is None:
            failed += 1
            continue
        try:
            result = format_source(source, str(path))
        except NovaError as e:
            _report([e], source)
            failed += 1
            continue
        if to_stdout:
            sys.stdout.write(result)
        elif result != source:
            changed += 1
            if check:
                print(f"would reformat {path}")
            else:
                path.write_text(result, encoding="utf-8")
                print(f"formatted {path}")
    if not to_stdout:
        verb = "would be reformatted" if check else "reformatted"
        print(f"{changed} file(s) {verb}" + (f", {failed} failed" if failed else "") + ".", file=sys.stderr)
    if failed:
        return EXIT_ERROR
    return EXIT_ERROR if (check and changed) else EXIT_OK


def cmd_tokens(args) -> int:
    if len(args) != 1:
        print("Usage: nova tokens <file.nova>", file=sys.stderr)
        return EXIT_USAGE
    source = _read(args[0])
    if source is None:
        return EXIT_ERROR
    try:
        for t in tokenize(source, args[0]):
            print(f"{t.line}:{t.column}\t{t.type.name}\t{t.value!r}")
    except NovaError as e:
        _report([e], source)
        return EXIT_ERROR
    return EXIT_OK


def cmd_ast(args) -> int:
    if len(args) != 1:
        print("Usage: nova ast <file.nova>", file=sys.stderr)
        return EXIT_USAGE
    source = _read(args[0])
    if source is None:
        return EXIT_ERROR
    try:
        print(json.dumps(parse(source, args[0]).to_dict(), indent=2))
    except NovaError as e:
        _report([e], source)
        return EXIT_ERROR
    return EXIT_OK


PLANNED = {"build", "test", "install", "create", "doc", "remove", "update", "list", "search"}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("help", "--help", "-h"):
        print(HELP, end="")
        return EXIT_OK
    command, rest = argv[0], argv[1:]
    if command in ("version", "--version", "-v"):
        print(f"NOVA {__version__}")
        return EXIT_OK
    if command == "run":
        return cmd_run(rest)
    if command == "check":
        return cmd_check(rest)
    if command == "format":
        return cmd_format(rest)
    if command == "repl":
        from .repl import run_repl
        return run_repl()
    if command == "tokens":
        return cmd_tokens(rest)
    if command == "ast":
        return cmd_ast(rest)
    if command in PLANNED:
        print(f"'nova {command}' is planned but not implemented yet.", file=sys.stderr)
        return EXIT_USAGE
    if command.endswith(".nova"):
        return cmd_run(argv)
    print(f"Unknown command '{command}'. Run 'nova help' to see the available commands.", file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
