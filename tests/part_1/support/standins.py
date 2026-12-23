"""Stand-ins for the libraries the old projects import and that are not installed. They do nothing and reach nothing."""
import importlib.abc
import importlib.machinery
import inspect
import os
import sys
import types

NAMES = set("""aiohttp aiokafka anthropic asyncpg boto3 botocore celery cohere elasticsearch flask greenlet influxdb_client joblib jwt
langchain_anthropic langchain_core langchain_openai langchain_text_splitters langgraph litellm mcp meilisearch motor openai psycopg
psycopg2 psycopg_pool pydantic_settings pymongo pymysql qdrant_client redis requests sqlalchemy stripe tenacity twilio""".split())


def is_dunder(name):
    return name.startswith("__") and name.endswith("__")


class Behaviour:
    """What any object of a stand-in accepts: attributes, calls, await, with, for."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        if is_dunder(name):
            raise AttributeError(name)
        return Thing()

    def __call__(self, *args, **kwargs):
        # @library.decorator and @library.decorator(...) give the function back
        if len(args) == 1 and not kwargs and (inspect.isfunction(args[0]) or inspect.isclass(args[0])):
            return args[0]
        return Thing()

    def __await__(self):
        return self
        yield

    async def __aenter__(self):
        return self

    async def __aexit__(self, *error):
        return False

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def __iter__(self):
        return iter(())

    async def __aiter__(self):
        return
        yield

    def __getitem__(self, key):
        return Thing()

    def __or__(self, other):
        return self

    __ror__ = __or__


class Thing(Behaviour):
    pass


class LibraryType(type):
    """A class of a stand-in can be subclassed, subscripted, and has any attribute."""

    def __getattr__(cls, name):
        if is_dunder(name) or name.startswith("_"):
            raise AttributeError(name)
        return Thing()

    def __getitem__(cls, key):
        return cls


def settings_module(module):
    from pydantic import BaseModel

    class BaseSettings(BaseModel):
        def __init__(self, **values):
            prefix = type(self).model_config.get("env_prefix", "")
            for name in type(self).model_fields:
                found = os.environ.get((prefix + name).upper())
                if found is not None:
                    values.setdefault(name, found)
            super().__init__(**values)

    module.BaseSettings, module.SettingsConfigDict = BaseSettings, dict


class Module(types.ModuleType):
    def __getattr__(self, name):
        if is_dunder(name):
            raise AttributeError(name)
        if name.endswith(("Error", "Exception")):
            value = type(name, (Exception,), {})
        elif name[0].isupper() and not name.isupper():
            value = LibraryType(name, (Behaviour,), {"__module__": self.__name__})
        else:
            value = Thing()
        setattr(self, name, value)
        return value


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.partition(".")[0] in NAMES:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)

    def create_module(self, spec):
        return Module(spec.name)

    def exec_module(self, module):
        if module.__name__ == "pydantic_settings":
            settings_module(module)


def install():
    sys.meta_path.insert(0, Finder())
