"""Background tasks run after the answer, called by the framework: nobody of the project."""
from fastapi import BackgroundTasks, Depends, FastAPI
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


def sync_task(name):
    return leaf(ran("sync_task", name))


async def async_task(name):
    return leaf(ran("async_task", name))


def broken_task(name):
    leaf(ran("broken_task", name, fails=True))
    raise ValueError("planned")


@app.get("/two/{name}")
async def two(name: str, tasks: BackgroundTasks):
    me = ran("two", name)
    tasks.add_task(async_task, name)
    tasks.add_task(sync_task, name)
    return leaf(me)


@app.get("/from_def/{name}")
def from_def(name: str, tasks: BackgroundTasks):
    tasks.add_task(sync_task, name)
    return leaf(ran("from_def", name))


@app.get("/broken/{name}")
async def broken(name: str, tasks: BackgroundTasks):
    """The second one never runs."""
    ran("broken", name)
    tasks.add_task(broken_task, name)
    tasks.add_task(sync_task, name)


async def connection(name: str):
    me = ran("connection", name)
    yield
    leaf(me)


def gives_work(name: str, tasks: BackgroundTasks):
    ran("gives_work", name)
    tasks.add_task(sync_task, name)


@app.get("/from_a_dependency/{name}", dependencies=[Depends(connection), Depends(gives_work)])
async def from_a_dependency(name: str):
    ran("from_a_dependency", name)
