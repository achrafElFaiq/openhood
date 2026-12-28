"""asyncio: awaiting, gathering, tasks that finish, fail, are cancelled or are left alone."""
import asyncio
import contextlib

from fastapi import FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


async def leaf(caller):
    return ran("leaf", caller)


async def work(caller):
    """Gives its turn to the other tasks before and after calling leaf."""
    me = ran("work", caller)
    await asyncio.sleep(0)
    await leaf(me)
    await asyncio.sleep(0)
    return await leaf(me)


async def broken(caller):
    me = ran("broken", caller, fails=True)
    await leaf(me)
    raise ValueError("planned")


async def forever(caller, started=None):
    me = ran("forever", caller, fails=False)  # being cancelled is not an error
    if started:
        started.set()
    try:
        await asyncio.Event().wait()
    finally:
        await leaf(me)


async def chain(caller, depth):
    me = ran("chain", caller)
    return await chain(me, depth - 1) if depth else await leaf(me)


@app.get("/await_chain/{name}")
async def await_chain(name: str):
    return await chain(ran("await_chain", name), 20)


@app.get("/gather/{name}")
async def gather(name: str):
    me = ran("gather", name)
    return await asyncio.gather(work(me), work(me), chain(me, 3), work(me))


@app.get("/gather_with_an_error/{name}")
async def gather_with_an_error(name: str):
    me = ran("gather_with_an_error", name)
    return [str(r) for r in await asyncio.gather(work(me), broken(me), work(me), return_exceptions=True)]


@app.get("/task_group/{name}")
async def task_group(name: str):
    me = ran("task_group", name)
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(work(me)) for _ in range(3)]
        await leaf(me)
    return [task.result() for task in tasks]


@app.get("/task_group_with_an_error/{name}")
async def task_group_with_an_error(name: str):
    """The error of one cancels the other. Only one other: the order in which several are cancelled is luck."""
    me = ran("task_group_with_an_error", name)
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(forever(me))
            group.create_task(broken(me))
    except* ValueError as errors:
        told = [str(e) for e in errors.exceptions]
    return told


async def starts_tasks(caller, depth):
    me = ran("starts_tasks", caller)
    if depth:
        await asyncio.gather(*(asyncio.create_task(starts_tasks(me, depth - 1)) for _ in range(2)))
    return me


@app.get("/tasks_starting_tasks/{name}")
async def tasks_starting_tasks(name: str):
    return await asyncio.create_task(starts_tasks(ran("tasks_starting_tasks", name), 4))


@app.get("/cancelled/{name}")
async def cancelled(name: str):
    me = ran("cancelled", name)
    started = asyncio.Event()
    task = asyncio.create_task(forever(me, started))
    await started.wait()
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    return await leaf(me)


@app.get("/cancelled_before_its_start/{name}")
async def cancelled_before_its_start(name: str):
    """The coroutine never runs."""
    me = ran("cancelled_before_its_start", name)
    task = asyncio.create_task(forever(me))
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    return await leaf(me)


@app.get("/timeouts/{name}")
async def timeouts(name: str):
    """`forever` never ends by itself: the timeout always wins."""
    me = ran("timeouts", name)
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(0.02):
            await forever(me)
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(forever(me), 0.02)
    return await asyncio.wait_for(work(me), 60)


@app.get("/shield_and_as_completed/{name}")
async def shield_and_as_completed(name: str):
    me = ran("shield_and_as_completed", name)
    await asyncio.shield(work(me))
    for first in asyncio.as_completed([work(me)]):
        await first
    done, _ = await asyncio.wait([asyncio.create_task(work(me))])
    return len(done)


async def created_later(starter):
    return await leaf(ran("created_later", starter[0]))


async def starts_it(caller, coroutine, starter):
    me = ran("starts_it", caller)
    starter.append(me)
    return await coroutine


def makes_it(caller, starter):
    ran("makes_it", caller)
    return created_later(starter)


@app.get("/created_here_awaited_there/{name}")
async def created_here_awaited_there(name: str):
    me = ran("created_here_awaited_there", name)
    starter = []
    return await starts_it(me, makes_it(me, starter), starter)


@app.get("/created_here_awaited_in_a_task/{name}")
async def created_here_awaited_in_a_task(name: str):
    me = ran("created_here_awaited_in_a_task", name)
    starter = []
    return await asyncio.create_task(starts_it(me, makes_it(me, starter), starter))


@app.get("/eager_tasks/{name}")
async def eager_tasks(name: str):
    """These tasks start inside create_task, before it returns."""
    me = ran("eager_tasks", name)
    loop = asyncio.get_running_loop()
    tasks = [asyncio.eager_task_factory(loop, work(me)) for _ in range(2)]
    await leaf(me)
    return await asyncio.gather(*tasks)


KEPT = set()


def last(caller):
    """It may start after the end of the request: the spec accepts that it is absent."""
    ran("last", caller, may_miss=True)


async def goes_on(caller, answered):
    me = ran("goes_on", caller)
    await answered.wait()
    for _ in range(20):
        await asyncio.sleep(0)
    last(me)


@app.get("/fire_and_forget/{name}")
async def fire_and_forget(name: str):
    """The task starts during the request and nobody waits for it."""
    me = ran("fire_and_forget", name)
    answered = asyncio.Event()
    task = asyncio.create_task(goes_on(me, answered))
    KEPT.add(task)
    task.add_done_callback(KEPT.discard)
    await asyncio.sleep(0)
    answered.set()
    return await leaf(me)


async def step(caller, mine, next_one):
    me = ran("step", caller)
    for _ in range(3):
        await mine.wait()
        mine.clear()
        await leaf(me)
        next_one.set()


@app.get("/one_after_the_other/{name}")
async def one_after_the_other(name: str):
    """Two tasks that take turns: each leaf must go to its own task."""
    me = ran("one_after_the_other", name)
    first, second = asyncio.Event(), asyncio.Event()
    first.set()
    await asyncio.gather(step(me, first, second), step(me, second, first))
    return me
