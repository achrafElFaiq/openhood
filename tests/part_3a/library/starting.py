"""Ways to start a function, used by the generated app of combinations.py. A library: it is never in the graph."""
import asyncio
import contextlib
import contextvars
import functools
import threading
from concurrent.futures import ThreadPoolExecutor

POOL = ThreadPoolExecutor(4)


def through_a_library(function, *args):
    return functools.partial(function, *args)()


def in_a_copied_context(function, *args):
    return contextvars.copy_context().run(function, *args)


def in_an_empty_context(function, *args):
    return contextvars.Context().run(function, *args)


def in_a_thread(function, *args):
    errors = []

    def target():
        try:
            function(*args)
        except Exception as error:
            errors.append(error)
    thread = threading.Thread(target=target)
    thread.start()
    thread.join()
    if errors:
        raise errors[0]


def in_a_shared_pool(function, *args):
    POOL.submit(function, *args).result()


def in_a_new_pool(function, *args):
    with ThreadPoolExecutor(1) as pool:
        pool.submit(function, *args).result()


async def to_thread(function, *args):
    await asyncio.to_thread(function, *args)


async def in_the_executor(function, *args):
    await asyncio.get_running_loop().run_in_executor(None, function, *args)


async def gathered(function, *args):
    await asyncio.gather(function(*args))


async def as_a_task(function, *args):
    await asyncio.create_task(function(*args))


async def in_a_task_group(function, *args):
    async with asyncio.TaskGroup() as group:
        group.create_task(function(*args))


async def with_a_timeout(function, *args):
    await asyncio.wait_for(function(*args), 60)


async def shielded(function, *args):
    await asyncio.shield(function(*args))


async def as_an_eager_task(function, *args):
    await asyncio.eager_task_factory(asyncio.get_running_loop(), function(*args))


async def as_a_task_in_an_empty_context(function, *args):
    await asyncio.create_task(function(*args), context=contextvars.Context())


async def in_another_loop(function, *args):
    await asyncio.to_thread(lambda: asyncio.run(function(*args)))


async def cancelled(function, *args):
    """The function is running when it is cancelled: it waits for something that never comes."""
    task = asyncio.create_task(function(*args))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


def read_all(generator_function, *args):
    for _ in generator_function(*args):
        pass


async def read_all_async(generator_function, *args):
    async for _ in generator_function(*args):
        pass


def enter(manager, *args):
    with manager(*args):
        pass


async def enter_async(manager, *args):
    async with manager(*args):
        pass
