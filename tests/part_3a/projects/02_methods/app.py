"""Methods, properties, and the special methods that Python calls by itself."""
import asyncio
import functools
from dataclasses import dataclass

from fastapi import FastAPI
from openhood import openhood
from truth import did, options, ran

app = FastAPI()
openhood(app, **options(__file__))


class Shop:
    def __new__(cls, caller):
        ran("Shop.__new__", caller)
        return super().__new__(cls)

    def __init__(self, caller):
        ran("Shop.__init__", caller)

    def sell(self, caller):
        me = ran("Shop.sell", caller)
        return [self.price(me), self.tax(me), self.open(me)]

    def price(self, caller):
        return ran("Shop.price", caller)

    @staticmethod
    def tax(caller):
        return ran("Shop.tax", caller)

    @classmethod
    def open(cls, caller):
        return ran("Shop.open", caller)


class BookShop(Shop):
    def __init__(self, caller):
        me = ran("BookShop.__init__", caller)
        super().__init__(me)

    def price(self, caller):
        me = ran("BookShop.price", caller)
        return super().price(me)


@app.get("/methods/{name}")
async def methods(name: str):
    me = ran("methods", name)
    return Shop(me).sell(me)


@app.get("/inherited/{name}")
async def inherited(name: str):
    me = ran("inherited", name)
    return BookShop(me).sell(me)


class Account:
    """`caller` is set by the route before each use: these methods cannot receive it."""

    caller = None

    @property
    def balance(self):
        return ran("Account.balance", self.caller)

    @balance.setter
    def balance(self, value):
        ran("Account.balance", self.caller)

    @functools.cached_property
    def history(self):
        return ran("Account.history", self.caller)


@app.get("/properties/{name}")
async def properties(name: str):
    account = Account()
    account.caller = me = ran("properties", name)
    account.balance = 3
    return [account.balance, account.balance, account.history, account.history]


class Box:
    caller = None

    def __enter__(self):
        ran("Box.__enter__", self.caller)
        return self

    def __exit__(self, *error):
        ran("Box.__exit__", self.caller)

    def __call__(self):
        return ran("Box.__call__", self.caller)

    def __len__(self):
        ran("Box.__len__", self.caller)
        return 2

    def __bool__(self):
        ran("Box.__bool__", self.caller)
        return True

    def __getitem__(self, key):
        return ran("Box.__getitem__", self.caller)

    def __setitem__(self, key, value):
        ran("Box.__setitem__", self.caller)

    def __contains__(self, key):
        ran("Box.__contains__", self.caller)
        return True

    def __iter__(self):
        me = ran("Box.__iter__", self.caller)
        yield me
        yield me

    def __eq__(self, other):
        ran("Box.__eq__", self.caller)
        return True

    def __hash__(self):
        ran("Box.__hash__", self.caller)
        return 1

    def __add__(self, other):
        return ran("Box.__add__", self.caller)

    def __getattr__(self, attribute):
        did(self.caller, f"somebody asks for box.{attribute}")
        return ran("Box.__getattr__", self.caller)


@app.get("/special_methods/{name}")
async def special_methods(name: str):
    box = Box()
    box.caller = ran("special_methods", name)
    with box:
        seen = [box(), len(box), bool(box), box[0], 1 in box, list(box), box == 1, hash(box), box + 1, box.unknown]
        box[0] = 1
    return seen


class Word:
    def __init__(self, caller):
        self.caller = ran("Word.__init__", caller)

    def __str__(self):
        return ran("Word.__str__", self.caller.partition("#")[0] + "#0")

    def __repr__(self):
        return ran("Word.__repr__", self.caller.partition("#")[0] + "#0")

    def __format__(self, how):
        return ran("Word.__format__", self.caller.partition("#")[0] + "#0")


@app.get("/texts_of_an_object/{name}")
async def texts_of_an_object(name: str):
    """The objects are kept in no variable. The route is always call 0 of its request."""
    me = ran("texts_of_an_object", name)
    return [str(Word(me)), repr(Word(me)), f"{Word(me)}"]


class Meta(type):
    def __call__(cls, caller):
        me = ran("Meta.__call__", caller)
        return super().__call__(me)


class Made(metaclass=Meta):
    def __init__(self, caller):
        ran("Made.__init__", caller)


class Field:
    def __get__(self, owner, kind=None):
        return ran("Field.__get__", owner.caller) if owner else self

    def __set__(self, owner, value):
        ran("Field.__set__", owner.caller)


class Form:
    caller = None
    size = Field()


@dataclass
class Point:
    caller: str

    def __post_init__(self):
        ran("Point.__post_init__", self.caller)


class Counting(dict):
    caller = None

    def __missing__(self, key):
        return ran("Counting.__missing__", self.caller)


class Temporary:
    def __init__(self, caller):
        self.caller = caller
        ran("Temporary.__init__", caller)

    def __del__(self):
        ran("Temporary.__del__", self.caller)


@app.get("/called_by_python/{name}")
async def called_by_python(name: str):
    """A metaclass, a descriptor, a dataclass, a dict with __missing__, and an object that is thrown away at once."""
    me = ran("called_by_python", name)
    Made(me)
    form, counting = Form(), Counting()
    form.caller = counting.caller = me
    form.size = 1
    Point(me)
    Temporary(me)
    return [form.size, counting["unknown"]]


class Session:
    caller = None

    async def __aenter__(self):
        ran("Session.__aenter__", self.caller)
        return self

    async def __aexit__(self, *error):
        ran("Session.__aexit__", self.caller)

    def __await__(self):
        me = ran("Session.__await__", self.caller)
        yield from asyncio.sleep(0).__await__()
        return me

    def __aiter__(self):
        ran("Session.__aiter__", self.caller)
        self.left = 2
        return self

    async def __anext__(self):
        me = ran("Session.__anext__", self.caller)  # its end is not an error
        if not self.left:
            raise StopAsyncIteration
        self.left -= 1
        return me


@app.get("/async_special_methods/{name}")
async def async_special_methods(name: str):
    session = Session()
    session.caller = ran("async_special_methods", name)
    async with session:
        return [await session, [item async for item in session]]
