"""Serve a project whose code does not call openhood: it is added here, outside the project's folder.

WATCH_TARGET is `module:app` or `module:factory()`. The server is given `watched:app`.
"""
import importlib
import os
import sys

SUPPORT = os.environ["WATCH_SUPPORT"]
sys.path.insert(0, SUPPORT)
import standins  # noqa: E402

sys.path.remove(SUPPORT)
standins.install()
standins.Behaviour.fetchmany = lambda self, *size: []  # a real cursor ends; without this, a project loops for ever

from fastapi import FastAPI  # noqa: E402
from openhood import openhood  # noqa: E402

module, _, name = os.environ["WATCH_TARGET"].partition(":")
app = getattr(importlib.import_module(module), name.removesuffix("()"))
if name.endswith("()"):
    app = app()
watched = app
while not isinstance(watched, FastAPI):  # the project serves a layer around its app
    watched = watched.app
openhood(watched, root=os.environ["WATCH_ROOT"])
