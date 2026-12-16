import sys


class CommandApp:
    def __init__(self, name):
        self.name = name
        self.commands = {}

    def get(self, path):
        def decorator(func):
            self.commands["get " + path] = func
            return func
        return decorator

    def post(self, path):
        def decorator(func):
            self.commands["post " + path] = func
            return func
        return decorator

    def run(self, argv=None):
        command = " ".join((argv or sys.argv[1:])[:2])
        handler = self.commands.get(command)
        if handler is None:
            raise SystemExit(f"{self.name}: unknown command {command!r}")
        return handler()
