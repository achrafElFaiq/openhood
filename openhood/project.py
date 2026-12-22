"""Which files are the project's."""

import os
from pathlib import Path

NOT_THE_PROJECT = {"node_modules", "__pycache__", "site-packages", "dist-packages"}


class ProjectFiles(dict):
    """files[absolute path] -> the path to show, or None for a file of a library.
    Nothing is listed at the start: a file is looked at once, the first time it is asked for."""

    def __init__(self, root: Path):
        self.root = root

    def __missing__(self, path):
        if not isinstance(path, str) or not os.path.isabs(path) or not path.endswith(".py"):
            return None                                            # not kept: a program can generate code without end
        self[path] = shown = self._look(path)
        return shown

    def _look(self, path):
        for file in (Path(os.path.abspath(path)), Path(path).resolve()):  # resolved: imported through a symbolic link
            if file.is_relative_to(self.root):
                inside = file.relative_to(self.root)
                return None if self._is_library(inside) else str(inside)
        return None

    def _is_library(self, inside: Path) -> bool:
        """In a virtual environment or a hidden folder of the project."""
        folders = inside.parts[:-1]
        if any(name.startswith(".") or name in NOT_THE_PROJECT for name in folders):
            return True
        return any((self.root / Path(*folders[:n]) / "pyvenv.cfg").exists() for n in range(1, len(folders) + 1))
