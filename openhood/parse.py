"""Reads Python source as a tree. Nothing is run."""

import ast
import warnings

NAME = "<openhood>"
# Python has already warned about the project's code when it imported it
warnings.filterwarnings("ignore", category=SyntaxWarning, module=NAME)
warnings.filterwarnings("ignore", category=DeprecationWarning, module=NAME)


def parse(source: str | bytes):
    """The syntax tree, or None when it is not valid Python, as in the middle of an edit."""
    try:
        return ast.parse(source, NAME)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
