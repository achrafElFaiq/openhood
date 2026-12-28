"""Values that are hard to turn into text, made outside the project so that making them is not in the graph.

`TOUCHED` tells which methods of the objects were called by somebody else than the app."""
import collections
import io
import threading
import time
import types
import weakref

TOUCHED = collections.defaultdict(list)


def hostile(name, bases=(), **methods):
    """An object whose special methods are the given ones. Each call to them is written in `touched`."""
    def watched(method_name, method):
        def call(self, *args):
            TOUCHED[name].append(method_name)
            return method(self, *args)
        return call
    return type("Hostile", bases, {key: watched(key, method) for key, method in methods.items()})


def refuses(error):
    def method(self, *args):
        raise error
    return method


def endless(self):
    while True:
        yield 1


def popping(self):
    while self:
        yield self.pop()


def counts(self):
    self.count = getattr(self, "count", 0) + 1
    return f"seen {self.count} times"


def slow(self):
    time.sleep(0.3)
    return "slow"


def dead_proxy():
    return weakref.proxy(threading.Event())


def recursive_list():
    items = [1]
    items.append(items)
    return items


def recursive_dict():
    items = {}
    items["self"] = [items]
    return items


def deep_list():
    items = []
    for _ in range(50_000):
        items = [items]
    return items


EVERY_METHOD = ("__repr__", "__str__", "__len__", "__iter__", "__eq__", "__hash__", "__bool__", "__getattr__", "__getitem__", "__contains__", "__format__", "__dir__", "__sizeof__", "__reduce_ex__", "__copy__", "__deepcopy__", "__int__", "__bytes__")
HOSTILE = {
    "everything_raises": lambda n: hostile(n, **{m: refuses(ValueError(m)) for m in EVERY_METHOD})(),
    "everything_exits": lambda n: hostile(n, **{m: refuses(SystemExit(m)) for m in EVERY_METHOD})(),
    "everything_interrupts": lambda n: hostile(n, **{m: refuses(KeyboardInterrupt()) for m in EVERY_METHOD})(),
    "every_attribute_raises": lambda n: hostile(n, __getattribute__=refuses(ValueError("no")))(),
    "every_attribute_exists": lambda n: hostile(n, __getattr__=lambda self, key: self)(),
    "repr_changes_the_object": lambda n: hostile(n, __repr__=counts, __str__=counts)(),
    "repr_is_slow": lambda n: hostile(n, __repr__=slow, __str__=slow)(),
    "repr_is_not_text": lambda n: hostile(n, __repr__=lambda self: 3, __str__=lambda self: None)(),
    "repr_calls_itself": lambda n: hostile(n, __repr__=lambda self: repr(self))(),
    "len_lies": lambda n: hostile(n, __len__=lambda self: -1, __getitem__=lambda self, i: i)(),
    "len_is_huge": lambda n: hostile(n, (list,), __len__=lambda self: 2**62)([1]),
    "iter_never_ends": lambda n: hostile(n, (list,), __iter__=endless)([1]),
    "list_emptied_by_reading": lambda n: hostile(n, (list,), __iter__=popping, __repr__=lambda self: str(list(popping(self))))([1, 2, 3]),
    "dict_emptied_by_reading": lambda n: hostile(n, (dict,), items=lambda self: [self.popitem()], keys=lambda self: [self.popitem()], __iter__=lambda self: iter([self.popitem()]))(a=1, b=2),
    "dict_that_fills_itself": lambda n: hostile(n, (dict,), __missing__=lambda self, key: self.setdefault(key, 1))(a=1),
    "text_that_lies": lambda n: hostile(n, (str,), __str__=refuses(ValueError("no")), __repr__=refuses(ValueError("no")), __len__=lambda self: 10**9, encode=refuses(ValueError("no")))("text"),
    "number_that_lies": lambda n: hostile(n, (int,), __repr__=refuses(ValueError("no")), __str__=refuses(ValueError("no")))(5),
    "class_is_a_lie": lambda n: type("Liar", (), {"__class__": property(refuses(ValueError("no")))})(),
    "dict_attribute_raises": lambda n: type("Liar", (), {"__dict__": property(refuses(ValueError("no")))})(),
    "class_without_a_repr": lambda n: type("Meta", (type,), {"__repr__": refuses(ValueError("no")), "__name__": property(refuses(ValueError("no")))})("Made", (), {}),
}
ORDINARY = {
    "dead_proxy": dead_proxy,
    "recursive_list": recursive_list,
    "recursive_dict": recursive_dict,
    "deep_list": deep_list,
    "huge_text": lambda: "x" * 20_000_000,
    "huge_bytes": lambda: bytes(20_000_000),
    "huge_list": lambda: list(range(500_000)),
    "huge_dict": lambda: dict.fromkeys(range(300_000)),
    "huge_number": lambda: 10**6000,
    "half_a_character": lambda: "a\ud800b",
    "zero_and_controls": lambda: "a\x00b\x1b[31m\r\n\u202e",
    "not_utf8": lambda: b"\xff\xfe\x00",
    "not_numbers": lambda: [float("nan"), float("inf"), complex(1, 2)],
    "odd_keys": lambda: {1: 1, "1": 2, None: 3, (1, 2): 4, b"b": 5, "\ud800": 6, float("nan"): 7},
    "lock": threading.Lock,
    "function": lambda: slow,
    "module": lambda: types,
}


LAZY = {
    "generator": lambda: (i for i in range(3)),
    "iterator": lambda: iter([0, 1, 2]),
    "map": lambda: map(int, "012"),
    "keys_of_a_dict": lambda: iter({0: 0, 1: 1, 2: 2}.keys()),
    "text_file": lambda: io.StringIO("0\n1\n2\n"),
    "bytes_file": lambda: io.BytesIO(b"0\n1\n2\n"),
}
