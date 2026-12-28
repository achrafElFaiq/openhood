"""Work that a function gives to another task or thread belongs to the request of the one who gives it.

Python carries nothing into a new thread, a thread pool, a task made with its own context, or a queue. So the moment where the work
changes hands is noted, from the functions of Python that do it. They are only listened to: nothing of the app is replaced.

A queue is read by workers that can live longer than the request that started them. What a worker does for another request is left
out of its own: a missing function can be accepted, a function in the wrong request cannot.
"""

from __future__ import annotations

import asyncio
import concurrent.futures.thread
import queue
import threading
import types
import weakref
from collections import deque

from . import graph
from .details.variables import variables_of
from .run import Run

_QUEUES = {"asyncio.queues", "asyncio.tasks", "asyncio.timeouts", "queue"}
_START_OF_A_TASK = {"asyncio.events", "asyncio.base_events", "asyncio.runners", "concurrent.futures.thread", "threading"}
_OVER = Run()                                                    # stands for a request that is over, and whose notebook is gone
_OVER.done = True
_PLAIN_VALUES = {type(None), int, float, bool, str, bytes}


class HandedWork:
    def __init__(self, files):
        self.files = files
        self.threads: dict[int, graph.Place | None] = {}         # id of a thread started, or of work given to a pool -> who gave it
        self.items: dict[tuple[int, int], deque] = {}            # (id of a queue, id of an item in it) -> the requests that put it
        work = concurrent.futures.thread._WorkItem
        self.starts = _by_code({
            threading.Thread.start: self._thread_is_given,
            threading.Thread._bootstrap_inner: self._thread_starts,
            work.__init__: self._thread_is_given,
            work.run: self._pool_work_starts,
            asyncio.create_task: self._task_is_made,
            asyncio.BaseEventLoop.create_task: self._task_is_made,
            asyncio.Queue.put_nowait: self._item_is_put,
            queue.Queue.put: self._item_is_put,
            asyncio.Queue.task_done: self._item_is_done,
            queue.Queue.task_done: self._item_is_done,
        })
        self.returns = _by_code({
            threading.Thread._bootstrap_inner: self._thread_ends,
            work.run: self._thread_ends,
            asyncio.Queue.get_nowait: self._item_is_taken,
            queue.Queue.get: self._item_is_taken,
        })
        self.fails = _by_code({asyncio.Queue.put_nowait: self._item_is_refused, queue.Queue.put: self._item_is_refused})

    def forget(self) -> None:
        """No request is followed any more."""
        self.threads.clear()
        self.items.clear()

    # -------------------------------------------------------------- tasks
    def _task_is_made(self, frame) -> None:
        """A task usually gets a copy of the context. It can also be made with an empty one, or with the one of an old request."""
        values, place = variables_of(frame), graph.place_above(frame)
        coroutine = values.get("coro")
        context = values["context"] if "context" in values else values.get("kwargs", {}).get("context")
        if place and type(coroutine) is types.CoroutineType and coroutine.cr_frame and graph.place_carried(context) != place:
            graph.place_of_task[coroutine.cr_frame] = place

    # -------------------------------------------------------------- threads
    def _thread_is_given(self, frame) -> None:
        self.threads[id(variables_of(frame)["self"])] = graph.place_above(frame)

    def _thread_starts(self, frame) -> None:
        graph.work_here_for(None)                                # a thread of a pool still has the place of its last work
        graph.place_of_thread[threading.get_ident()] = self.threads.pop(id(variables_of(frame)["self"]), None)

    _pool_work_starts = _thread_starts                           # a thread of a pool belongs to its work of the moment

    def _thread_ends(self, frame, value) -> None:
        graph.place_of_thread.pop(threading.get_ident(), None)

    # -------------------------------------------------------------- queues
    def _item_is_put(self, frame) -> None:
        place = graph.place_above(frame)
        if place is None:
            return
        self._item_is_done(frame)                                # a worker that puts something has finished with what it took
        key, item = _key(frame), variables_of(frame)["item"]
        had_put_it = place.run.taken.pop(key, None)
        is_given_back = had_put_it is False and type(item) not in _PLAIN_VALUES       # a number can be given twice, a connection cannot
        if not is_given_back:                                    # a connection given back to its pool is not work to do
            self.items.setdefault(key, deque()).append(weakref.ref(place.run))

    def _item_is_refused(self, frame) -> None:
        """The queue is full."""
        if put := self.items.get(_key(frame)):
            put.pop()

    def _item_is_taken(self, frame, item) -> None:
        key = id(variables_of(frame)["self"]), id(item)
        giver, place = self._giver(key), graph.place_above(frame)
        if place and not place.loan:
            place.run.taken[key] = giver is place.run
        reader = _reader(frame)
        if reader is None:
            self._worker_takes(graph.worker_that_waits(place), giver, 0)
        elif self.files[reader.f_code.co_filename] is None:      # the queue of a library
            return
        elif call := graph.call_above(reader):
            self._worker_takes(graph.worker_of(call), giver, _functions_between(self.files, reader, call))
            graph.tell_context(call)
        elif graph.is_in_no_graph(place):
            graph.work_here_for(giver)

    def _worker_takes(self, worker: list, giver, functions_that_took: int) -> None:
        if not worker:                                           # the request itself: it goes on with what it finds
            return
        own, loan = worker[0].run, worker[0].works_for and worker[0].works_for.loan
        if giver and giver is not own:
            graph.lend(worker, giver)
            return
        if loan:
            loan.functions_that_took += functions_that_took
            if loan.functions_started > loan.functions_that_took:      # else it takes several jobs before it works: the other one waits
                graph.take_back(worker)

    def _item_is_done(self, frame) -> None:
        """The same as a function that worked on it."""
        if (place := graph.place_above(frame)) and place.loan:
            place.loan.functions_started += 1

    def _giver(self, key):
        """The request that put this item."""
        put = self.items.get(key)
        giver = put.popleft() if put else None
        if not put:
            self.items.pop(key, None)
        return giver and (giver() or _OVER)


def _reader(frame):
    """The function that asked the queue for an item. None when nobody did but a task or a thread made for that: `create_task(jobs.get())`."""
    while frame is not None and frame.f_globals.get("__name__") in _QUEUES:
        frame = frame.f_back
    return None if frame is None or frame.f_globals.get("__name__") in _START_OF_A_TASK else frame


def _functions_between(files, frame, call) -> int:
    count = 0
    while frame is not None and frame is not call.frame:
        count += files.has_function(frame.f_code)
        frame = frame.f_back
    return count


def _by_code(functions: dict) -> dict:
    return {function.__code__: method for function, method in functions.items()}


def _key(frame) -> tuple[int, int]:
    values = variables_of(frame)
    return id(values["self"]), id(values["item"])
