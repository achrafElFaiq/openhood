"""Which files are the project's."""

import inspect
import os
import sys
from pathlib import Path

NOT_THE_PROJECT = {"node_modules", "__pycache__", "site-packages", "dist-packages"}


class ProjectFiles(dict):
    """files[absolute path] -> the path to show, or None for a file of a library.
    Nothing is listed at the start: a file is looked at once, the first time it is asked for."""

    def __init__(self, root: Path):
        self.root = root
        self.sources: dict[str, tuple[float, bytes]] = {}      # shown path -> (when it was changed, its source)

    def __missing__(self, path):
        if not isinstance(path, str) or not os.path.isabs(path) or not path.endswith(".py"):
            return None                                            # not kept: a program can generate code without end
        self[path] = shown = self._look(path)
        return shown

    def has_function(self, code) -> bool:
        """This code is a function written in the project: not a library's, nor a module, a class body, a lambda, or the `__annotate__`
        that Python writes to compute the types of the arguments."""
        is_written = code.co_name[0] != "<" and code.co_name != "__annotate__" and bool(code.co_flags & inspect.CO_OPTIMIZED)
        return is_written and self[code.co_filename] is not None

    def source(self, file: str) -> tuple[float, bytes]:
        """The source of a file as it was when one of its functions first ran: it can be edited right after."""
        if file not in self.sources:
            path = self.root / file
            try:
                self.sources[file] = path.stat().st_mtime, path.read_bytes()
            except OSError:
                self.sources[file] = 0, b""
        return self.sources[file]

    def _look(self, path):
        if not os.path.exists(path) and not _imported(path):
            return None                                            # generated code that only bears the name of a file
        for file in (Path(os.path.abspath(path)), Path(path).resolve()):  # resolved: imported through a symbolic link
            if file.is_relative_to(self.root):
                inside = file.relative_to(self.root)
                return None if self._is_library(inside) else str(inside)
        return None

    def _is_library(self, inside: Path) -> bool:
        """In a virtual environment or a hidden folder of the project."""
        folders = inside.parts[:-1]
        if any(name.startswith(".") or name.casefold() in NOT_THE_PROJECT for name in folders):
            return True
        return any((self.root / Path(*folders[:n]) / "pyvenv.cfg").exists() for n in range(1, len(folders) + 1))


def _imported(path) -> bool:
    """A module came from this file, even if it was deleted since."""
    return any(getattr(module, "__file__", None) == path for module in list(sys.modules.values()))
