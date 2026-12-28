"""What the app can see of itself: it must be the same without OpenHood. The answer is what is compared."""
import asyncio
import contextvars
import functools
import inspect
import sys
import threading
import traceback

from fastapi import FastAPI
from openhood import openhood
from truth import did, options, ran

app = FastAPI()
openhood(app, **options(__file__))


def broken(caller, number: int = 3) -> str:
    """Its documentation."""
    ran("broken", caller, fails=True)
    raise ValueError("planned", number)


async def waits(caller):
    ran("waits", caller)
    await asyncio.sleep(0)
    return "result"


def items(caller):
    ran("items", caller)
    received = yield 1
    yield received
    return "end"


@app.get("/errors/{name}")
async def errors(name: str):
    me = ran("errors", name)
    try:
        try:
            broken(me)
        except ValueError as error:
            raise KeyError("second") from error
    except KeyError as error:
        frames = [(frame.name, frame.line) for frame in traceback.extract_tb(error.__traceback__)]
        first = error.__cause__
        return [repr(error), repr(first), first.args, getattr(first, "__notes__", None), frames, len(traceback.extract_tb(first.__traceback__))]


@app.get("/functions/{name}")
async def functions(name: str):
    ran("functions", name)
    return [str(inspect.signature(broken)), broken.__doc__, broken.__qualname__, broken.__defaults__, type(broken).__name__, broken.__code__.co_name,
            sorted(vars(broken)), inspect.iscoroutinefunction(waits), inspect.isgeneratorfunction(items), inspect.getsource(waits)]


@app.get("/kinds_of_objects/{name}")
async def kinds_of_objects(name: str):
    me = ran("kinds_of_objects", name)
    coroutine, generator = waits(me), items(me)
    told = [type(coroutine).__name__, type(generator).__name__, coroutine.__qualname__, next(generator), generator.send("sent")]
    try:
        next(generator)
    except StopIteration as end:
        told.append(end.value)
    task = asyncio.create_task(coroutine)
    told += [type(task).__module__, task.get_coro() is coroutine, await task, task.done()]
    return told


@app.get("/stack/{name}")
async def stack(name: str):
    """The functions above: the first ones, seen from the route."""
    ran("stack", name)
    frame, seen = sys._getframe(), []
    while frame:
        seen.append(frame.f_code.co_name)
        frame = frame.f_back
    return seen[:3]


def how_deep(depth=0):
    try:
        return how_deep(depth + 1)
    except RecursionError:
        return depth


@app.get("/recursion_limit/{name}")
def recursion_limit(name: str):
    """In a new thread, so that the depth depends only on this function. Its 1,000 calls say nothing of themselves."""
    ran("recursion_limit", name)
    depths = []
    thread = threading.Thread(target=lambda: depths.append(how_deep()))
    thread.start()
    thread.join()
    return depths


@app.get("/order_of_the_actions/{name}")
async def order_of_the_actions(name: str):
    me = ran("order_of_the_actions", name)

    async def acts(number):
        ran("order_of_the_actions.<locals>.acts", me)
        for step in range(5):
            did(me, f"{number} does {step}")
            await asyncio.sleep(0)

    await asyncio.gather(*(acts(number) for number in range(5)))
    asyncio.get_running_loop().call_soon(functools.partial(did, me, "called soon"))
    did(me, "before the turn")
    await asyncio.sleep(0)
    did(me, "after the turn")
    return len(asyncio.all_tasks()) > 0


@app.get("/same_objects/{name}")
async def same_objects(name: str):
    """What a function receives and returns is the very same object."""
    me = ran("same_objects", name)
    value = object()

    def gives(received):
        ran("same_objects.<locals>.gives", me)
        return received, received is value

    context = contextvars.copy_context()
    returned, same = gives(value)
    return [same, returned is value, contextvars.copy_context() == context, sys.gettrace() is None, sys.getprofile() is None]
