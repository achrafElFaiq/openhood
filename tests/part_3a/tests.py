"""The list of the tests. One line for each route: its address, and how many calls its functions tell."""
from dataclasses import dataclass, field


@dataclass
class Case:
    calls: int  # not counting the ones that may be absent. It proves that the app did what its author believes
    method: str = "GET"
    body: bytes | None = None
    headers: dict = field(default_factory=dict)
    query: str = ""
    status: int = 200
    messages: list | None = None  # for a WebSocket: what the visitor sends
    any_order: bool = False  # several threads at the same time: the order is not known
    others: dict = field(default_factory=dict)  # requests that this one causes: end of their address -> calls
    graph: bool = True  # False: the functions say nothing of themselves, only the answers are compared
    many: bool = True  # False: works once only
    is_a_depth: bool = False  # the answer is how deep a recursion went
    listed: bool = True  # False: it matches no route


JSON = {"Content-Type": "application/json"}

# Something still runs when the next call starts: a task, a thread, a generator or a dependency not closed yet
OVERLAP = {
    "05_generators": {"/interleaved", "/created_started_finished_elsewhere", "/context_managers"},
    "06_async_generators": {"/context_managers"},
    "08_tasks": {"/gather", "/gather_with_an_error", "/task_group", "/task_group_with_an_error", "/tasks_starting_tasks", "/eager_tasks",
                 "/fire_and_forget", "/one_after_the_other"},
    "09_threads": {"/map", "/threads_taking_turns"},
    "11_contextvars": {"/own_variable"},
    "12_dependencies": {"/with_yield", "/with_yield_and_def", "/error_given_to_the_dependency"},
    "16_background_tasks": {"/from_a_dependency"},
    "18_websockets": {"/two_tasks"},
    "19_many_calls": {"/tasks"},
    "20_calls_itself": {"/async_client"},
    "25_objects_are_freed": {"/tasks_and_threads"},
    "27_what_the_app_sees": {"/order_of_the_actions"},
    "28_queues": {"/own_pool"},
}

# project: {address without the name of the request: calls or Case}
CASES = {
    "01_plain_calls": {"/async_route": 6, "/sync_route": 4, "/loop": 11, "/recursion": 81, "/arguments": 6},
    "02_methods": {
        "/methods": 7, "/inherited": 9, "/properties": 5, "/special_methods": 15, "/texts_of_an_object": 7,
        "/called_by_python": 9, "/async_special_methods": 8,
    },
    "03_decorators": {"/one": 3, "/three": 6, "/a_class": 3, "/async_wrapper": 3, "/on_the_fly": 3, "/decorated_route": 2},
    "04_nested_functions": {
        "/closure": 9, "/three_levels": 4, "/through_a_lambda": 3, "/through_comprehensions": 9, "/through_a_class_body": 3,
        "/class_made_in_a_request": 2,
    },
    "05_generators": {
        "/all_items": 52, "/interleaved": 13, "/never_started": 2, "/closed": 4, "/thrown_away": 4, "/thrown_into": 4, "/sent_to": 6,
        "/created_started_finished_elsewhere": 7, "/recursive": 32, "/context_managers": 10, "/through_a_generator_expression": 9,
    },
    "06_async_generators": {
        "/all_items": 52, "/never_started": 2, "/closed": 4, "/thrown_into": 4, "/sent_to": 4, "/thrown_away": 4,
        "/created_here_started_in_a_task": 4, "/context_managers": 8,
    },
    "07_exceptions": {
        "/handled": 7, "/again_and_chained": 6, "/in_finally": 8, "/groups": 7, "/exception_of_the_project": 3,
        "/unhandled": Case(4, status=500), "/http_error": Case(2, status=418), "/not_ordinary": 3,
    },
    "08_tasks": {
        "/await_chain": 23, "/gather": 15, "/gather_with_an_error": 9, "/task_group": 11, "/task_group_with_an_error": 5,
        "/tasks_starting_tasks": 32, "/cancelled": 4, "/cancelled_before_its_start": 2, "/timeouts": 8, "/shield_and_as_completed": 10,
        "/created_here_awaited_there": 5, "/created_here_awaited_in_a_task": 5, "/eager_tasks": 8, "/fire_and_forget": 3,
        "/one_after_the_other": 9,
    },
    "09_threads": {
        "/to_thread": 6, "/run_in_executor": 5, "/submit": 8, "/submit_to_the_shared_pool": 11, "/map": Case(20, any_order=True),
        "/pool_with_an_initializer": 4, "/raw_thread": 8, "/thread_starting_threads": 8, "/thread_class": 5, "/thread_started_elsewhere": 4,
        "/another_event_loop": 8, "/thread_giving_work_to_the_loop": 4, "/threads_taking_turns": Case(9, any_order=True),
        "/generator_moving_between_threads": 5,
    },
    "10_callbacks": {
        "/builtins": 13, "/functools": 5, "/standard_library": 8, "/object_thrown_away": 2, "/finished_future": 2, "/call_soon": 4,
        "/done_callback_of_a_task": 3,
    },
    "11_contextvars": {
        "/own_variable": 8, "/copied_context": 5, "/empty_context": 4, "/task_in_an_empty_context": 4, "/thread_with_a_copied_context": 6,
    },
    "12_dependencies": {
        "/simple": 6, "/with_yield": 8, "/with_yield_and_def": 8, "/nested": 5, "/classes": 3, "/refused": Case(3, status=403),
        "/error_given_to_the_dependency": Case(3, status=500),
        "/body": Case(3, "POST", b'{"caller": "NAME", "title": "Emma"}', JSON),
    },
    "13_base_middleware": {"/async_route": 6, "/sync_route": 6},
    "14_asgi_middleware": {"/async_route": 9, "/sync_route": 9, "/refused": Case(7, status=403), "/no_route": Case(7, status=403, many=False, listed=False)},
    "15_exception_handlers": {
        "/of_the_project": Case(4, status=503), "/of_the_framework": Case(4, status=409), "/bad_request": Case(2, status=422),
        "/anything": Case(4, status=500),
    },
    "16_background_tasks": {"/two": 6, "/from_def": 4, "/broken": 3, "/from_a_dependency": 6},
    "17_streaming": {"/async_generator": 8, "/sync_generator": 8, "/broken_generator": 3, "/route_that_yields": 4},
    "18_websockets": {"/echo": Case(6, messages=["one", "two"], status=101), "/two_tasks": Case(10, messages=["one", "two"], status=101, any_order=True)},
    "19_many_calls": {"/exactly_5000": 5000, "/one_too_many": 5001, "/branches": 9001, "/tasks": 7008, "/deep": 702},
    "20_calls_itself": {
        "/async_client": Case(5, others={"-one": 2, "-two": 2}), "/sync_client": Case(2, others={"-one": 2}),
        "/without_network": Case(2, others={"-one": 2}),
    },
    "21_workers_started_with_the_app": {"/tasks/direct": 1, "/tasks/task": 1, "/tasks/thread": 1, "/threads/direct": 1, "/threads/thread": 1},
    "23_package": {"/router": 4, "/mounted/book": 3, "/import": Case(2, many=False)},
    "24_values": {"/never_awaited": 3, "/error_without_a_text": 3, "/class_of_the_project": 5, "/changed_later": 2, "/names_of_the_arguments": 4, "/other_values": 3},
    "25_objects_are_freed": {
        "/arguments_and_results": 6, "/errors": 4, "/generators": 7, "/tasks_and_threads": 15, "/unhandled": Case(4, status=500),
        "/del_of_a_variable": 3,
    },
    "26_secrets": {
        "/argument": 2, "/other_names": 9, "/with_quotes": 4, "/bytes_of_a_secret": 3, "/attributes": 4, "/nested": 3,
        "/pairs": 2, "/then_under_another_name": 5, "/first_under_another_name": 4, "/variable": 3, "/error_message": 3, "/unhandled_error": Case(2, status=500),
        "/http_error": Case(2, status=400), "/answer": 1, "/field_then_another_name": 3, "/query": Case(2, query="?api_key=LONG"),
        "/header": Case(3, headers={"X-Api-Key": "LONG", "Authorization": "BEARER", "Cookie": "session=LONG"}),
        "/body": Case(2, "POST", b'{"user": "ann", "password": "LONG"}', JSON),
        "/forms_of_keys": 13, "/cut_in_a_long_text": 752, "/cut_in_a_long_password": 3, "/ordinary_values": 7,
    },
    "28_queues": {
        "/own_pool": Case(9, any_order=True), "/reads_from_others": Case(4, others={}), "/gives_to_others": 2, "/with_a_timeout": 5, "/full_queue": 4,
    },
    "27_what_the_app_sees": {
        "/errors": 2, "/functions": 1, "/kinds_of_objects": 3, "/stack": 1, "/recursion_limit": Case(1, graph=False, is_a_depth=True),
        "/order_of_the_actions": 6, "/same_objects": 2,
    },
}
# Another request comes and goes during the first one: the end of its name -> how many calls it tells
GIVES_TWO, COMES_AND_GOES = {"-one": 2, "-two": 2}, {"-one": 2}
THREE_OTHERS = {"-one": 2, "-two": 2, "-three": 2}
CASES |= {
    "30_workers_of_an_open_request": {
        f"/one_by_one/{where}/{kind}/{item}": Case(12, others=GIVES_TWO, any_order=where == "threads")
        for where in ("tasks", "threads") for kind in ("fifo", "lifo", "priority") for item in ("none", "number", "text")
    } | {f"/all_waiting/{where}/{item}": Case(12, others=GIVES_TWO, any_order=where == "threads")
         for where in ("tasks", "threads") for item in ("none", "number", "text")},
    "31_ways_of_taking_a_job": {address: Case(calls, others=COMES_AND_GOES) for address, calls in {
        "/worker/with_wait_for": 9, "/worker/with_impatience": 9, "/worker/without_waiting": 9, "/worker/in_a_task_for_get": 9,
        "/worker/in_a_thread_for_get": 9, "/worker/with_a_function": 9, "/worker/with_a_generator": 10, "/worker/a_task_for_each_job": 11,
        "/worker/through_a_second_queue": 10, "/worker/with_iter": 9, "/worker/with_join": 9, "/worker/polling": 9, "/one_job_only": 7,
        "/slots/number": 9, "/slots/object": 9, "/several_then_work/mo": 4, "/several_then_work/om": 4, "/several_then_work/mom": 5,
    }.items()},
    "32_queues_without_jobs": {address: Case(calls, others=THREE_OTHERS) for address, calls in {
        "/pool_in_a_task": 6, "/pool_in_the_route": 4, "/pool_in_a_thread": 6, "/pool_in_a_def": 4, "/created_when_needed": 8,
        "/pool_in_a_dependency": 6, "/pool_in_a_sync_dependency": 6, "/news_in_a_stream": 5, "/created_and_used_by_others": 7,
    }.items()} | {f"/created_by_another/{where}": Case(calls, others=COMES_AND_GOES) for where, calls in (("route", 5), ("task", 3), ("thread", 3))} | {
        "/asks_the_worker_of_another": 5, "/question_and_answer": 8, "/stream_fed_by_a_task": Case(13, any_order=True),
    },
    "33_ways_of_giving_a_job": {address: Case(calls, others={"-one": 3}) for address, calls in {
        "/given/directly": 11, "/given/by_a_task": 11, "/given/by_a_timer": 11, "/given/by_a_thread": 11, "/given/by_a_thread_that_waits": 11,
        "/tried_twice": 15, "/put_back_for_another_worker": 12, "/changed_in_the_queue": 11, "/same_item_after_a_get": 3,
        "/pool_of_threads": 11, "/to_thread": 11, "/waiting_for_a_place": 10,
    }.items()},
    "34_after_a_job_of_another": {address: Case(calls, others={"-one": 1}) for address, calls in {
        "/submit": 9, "/run_in_executor": 5, "/with_its_context": 5, "/another_loop": 5,
    }.items()} | {"/a_third_request": Case(3, others={"-one": 1, "-two": 3})},
    "35_more_ways_to_be_called": {
        "/classes_made_in_a_request": 9, "/methods_called_by_python": 14, "/class_with_ready_made_methods": 5, "/callbacks_of_libraries": 5,
        "/exit_stacks": 8, "/manager_as_a_decorator": 9, "/copied_functions": 7, "/coroutines_moved_by_hand": 9, "/tasks_of_anyio": 6,
        "/threads_of_the_framework": 8, "/from_def_to_the_loop": 6, "/tasks_started_by_callbacks": 4, "/callback_of_a_future_of_a_pool": 3, "/eager_tasks_for_all": 6, "/async_generator_read_by_several_tasks": 6, "/pydantic": 6,
        "/groups_of_errors": 5,
    },
    "36_secrets_shown": {f"/shown/{what}": Case(0, graph=False, many=False) for what in (
        "key_of_a_dict", "key_after_a_line_end", "token_after_a_line_end", "bearer_after_a_tab", "first_given_then_a_field", "cookie", "cookies")},
    "37_between_requests": {
        "/future_finished_by_another": Case(6, others=COMES_AND_GOES),
        "/thirty_at_once": Case(2, others={f"-{number}": 14 for number in range(30)}, many=False),
    },
    "38_objects_in_queues": {f"/{what}": Case(0, graph=False, many=False) for what in (
        "freed/taken_by_a_task", "freed/taken_by_a_thread", "freed/taken_by_the_worker_of_another", "freed/queue_thrown_away",
        "freed/given_back_twice", "freed/in_a_context", "freed/asked_by_a_future", "looked_at/in_a_queue", "looked_at/in_a_thread_queue",
        "looked_at/as_an_argument", "looked_at/as_an_error")},
    "39_queues_under_a_middleware": {address: Case(calls, others={"-one": 1}) for address, calls in {
        "/route": 4, "/route_def": 4, "/dependency": 6, "/dependency_def": 6, "/stream": 4}.items()},
}
# These workers are threads: nobody knows if they start before the first job is given
for project, addresses in {"31_ways_of_taking_a_job": ("/worker/with_iter", "/worker/with_join", "/worker/polling"),
                           "33_ways_of_giving_a_job": ("/pool_of_threads", "/to_thread")}.items():
    for address in addresses:
        CASES[project][address].any_order = True
# The worker, the pool or the other request is open while the rest goes on
OVERLAP |= {project: set(CASES[project]) for project in CASES if project >= "30"}
KINDS_OF_VALUES = {
    "hostile": """everything_raises everything_exits everything_interrupts every_attribute_raises every_attribute_exists repr_changes_the_object
        repr_is_slow repr_is_not_text repr_calls_itself len_lies len_is_huge iter_never_ends list_emptied_by_reading dict_emptied_by_reading
        dict_that_fills_itself text_that_lies number_that_lies class_is_a_lie dict_attribute_raises class_without_a_repr""",
    "ordinary": """dead_proxy recursive_list recursive_dict deep_list huge_text huge_bytes huge_list huge_dict huge_number half_a_character
        zero_and_controls not_utf8 not_numbers odd_keys lock function module""",
    "lazy": "generator iterator map keys_of_a_dict text_file bytes_file",
}
CASES["24_values"] |= {f"/{family}/{kind}": 4 for family, kinds in KINDS_OF_VALUES.items() for kind in kinds.split()}

# What must be shown of a value: (address, function, input or output, texts that are there, texts that are not)
# For "names": all the names of the arguments, sorted. `self` and `cls` are left out
SHOWN = [
    ("/changed_later", "grow", "input", ["original", "first"], ["added-by-grow", "changed-by-grow", "added-by-the-route"]),
    ("/changed_later", "grow", "output", ["added-by-grow", "changed-by-grow"], ["added-by-the-route"]),
    ("/changed_later", "changed_later", "output", ["added-by-the-route"], []),
    ("/names_of_the_arguments", "Counter.make", "names", ["caller", "start"], []),
    ("/names_of_the_arguments", "Counter.make", "input", ["41"], []),
    ("/names_of_the_arguments", "Counter.move", "names", ["caller", "options", "steps", "times"], []),
    ("/names_of_the_arguments", "Counter.move", "input", ["7", "8", "2", "colour", "blue"], []),
    ("/names_of_the_arguments", "Counter.move", "output", ["71"], []),
    ("/other_values", "rebinds", "input", ["original-text"], ["REBOUND"]),
    ("/other_values", "rebinds", "output", ["done"], []),
    ("/other_values", "three", "output", None, []),
]

# Values hidden under their own name only: they must still be shown under another one
STILL_SHOWN = ["monkey", "ab1", "12345"]


def case_of(value):
    return value if isinstance(value, Case) else Case(value)
