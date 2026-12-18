"""Interactive NOVA shell (`nova repl`)."""

from __future__ import annotations

import sys

from .. import __version__
from ..errors import LexError, NovaError
from ..interpreter import Interpreter, show_value
from ..parser import parse
from ..semantic import Analyzer

BANNER = f"""NOVA Interactive Shell (v{__version__})
Type 'exit' to quit. Blocks end with an empty line."""


def _needs_more(source: str) -> bool:
    """True if the input is an unfinished block or has unclosed brackets."""
    last = source.rstrip("\n").split("\n")[-1]
    if source.count("\n") == 0 and last.rstrip().endswith(":"):
        return True
    try:
        parse(source, "<repl>")
    except LexError as e:
        return "never closed" in e.message
    except NovaError:
        return False
    return False


class Repl:
    def __init__(self, stdin=None, stdout=None, stderr=None):
        self.stdin = stdin or sys.stdin
        self.stdout = stdout or sys.stdout
        self.stderr = stderr or sys.stderr
        self.analyzer = Analyzer("<repl>", repl=True)
        self.interp = Interpreter("<repl>", stdout=self.stdout, stdin=self.stdin, repl=True)
        self.interactive = hasattr(self.stdin, "isatty") and self.stdin.isatty()

    def prompt(self, text):
        if self.interactive:
            try:
                return input(text)
            except EOFError:
                return None
        line = self.stdin.readline()
        return None if line == "" else line.rstrip("\n")

    def read_entry(self):
        first = self.prompt("nova> ")
        if first is None:
            return None
        lines = [first]
        in_block = first.rstrip().endswith(":")
        while in_block or _needs_more("\n".join(lines)):
            more = self.prompt("...   ")
            if more is None or (in_block and more.strip() == ""):
                break
            lines.append(more)
        return "\n".join(lines)

    def execute(self, source: str):
        try:
            program = parse(source, "<repl>")
            errors = self.analyzer.analyze(program)
            if errors:
                for e in errors:
                    print(e.render(source), file=self.stderr)
                return
            value = self.interp.run(program)
            if value is not None:
                print(show_value(value), file=self.stdout)
        except NovaError as e:
            print(e.render(source), file=self.stderr)

    def loop(self) -> int:
        print(BANNER, file=self.stdout)
        while True:
            try:
                entry = self.read_entry()
            except KeyboardInterrupt:
                print("\n(Interrupted. Type 'exit' to quit.)", file=self.stdout)
                continue
            if entry is None or entry.strip() in ("exit", "quit", "exit()"):
                print("Goodbye!", file=self.stdout)
                return 0
            if not entry.strip():
                continue
            try:
                self.execute(entry)
            except KeyboardInterrupt:
                print("\n(Interrupted.)", file=self.stderr)
            self.stdout.flush()


def run_repl() -> int:
    return Repl().loop()
