"""NOVA: a readable, strongly typed general-purpose programming language.

Pipeline: source -> lexer -> tokens -> parser -> AST -> semantic analysis -> interpreter.
"""

__version__ = "0.2.0"

from .pipeline import check_source, run_source  # noqa: E402,F401
