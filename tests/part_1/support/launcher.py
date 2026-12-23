"""Serve an old project, with openhood added from outside its code.

    python launcher.py <project folder> <module:app or module:factory()> <port>

It lives outside the project's folder and defines no route, so nothing of it can be read as part of the app.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
folder, target, port = sys.argv[1:]
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE] + [HERE]
import standins  # noqa: E402

sys.path.remove(HERE)
standins.install()
sys.path.insert(0, folder)

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from openhood import openhood  # noqa: E402

module, _, name = target.partition(":")
served = getattr(importlib.import_module(module), name.removesuffix("()"))
if name.endswith("()"):
    served = served()
app = served
while not isinstance(app, FastAPI):  # the project serves a middleware around its app
    app = app.app
openhood(app, port=int(os.environ["PAGE_PORT"]), root=folder)
uvicorn.run(served, port=int(port))
