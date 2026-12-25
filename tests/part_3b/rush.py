"""What the project 02_rush must answer and call, known in advance from the number in the path."""
from compare import list_problems, note_problems, structure_problems


def paths(route, count, first=0):
    return [f"/{route}/{n}" for n in range(first, first + count)]


def answer_problems(replies):
    problems = [f"{reply.path}: expected 200 {total(reply.path)}, got {reply.status} {reply.body[:80]}"
                for reply in replies if (reply.status, reply.body) != (200, str(total(reply.path)).encode())]
    return problems[:3]


def total(path):
    _, route, n = path.split("/")
    n = int(n)
    return {"few": n + 1, "some": 24 * n + 300, "many": sum(i + i % 24 + 1 for i in range(999))}[route]


def notes(path):
    """The calls of one request, as the app would write them down."""
    _, route, n = path.split("/")
    n = int(n)
    steps = {"few": [(1, n)], "some": [(i, n) for i in range(1, 25)], "many": [(i % 24 + 1, i) for i in range(999)]}[route]
    return [note(route, None, n, total(path))] + [note(f"step_{i:02}", route, given, given + i) for i, given in steps]


def note(qualname, parent, n, output):
    return {"qualname": qualname, "parent": parent, "input": {"n": str(n)}, "output": str(output), "error": None, "message": None}


def whole_problems(dashboard, listed, sample=None):
    """Each listed request (or some of them) has all its calls."""
    problems = []
    for request in listed[::max(1, len(listed) // sample)] if sample else listed:
        saved = dashboard.saved(request["id"])
        problems += [f"{request['path']}: {problem}" for problem in structure_problems(saved) + note_problems(notes(request["path"]), saved)]
        if len(problems) > 5:
            break
    return problems


def saved_problems(dashboard, sent_paths, sample=100):
    """All of them, once, whole, and none lost."""
    listed, state = dashboard.wait_for(len(sent_paths)), dashboard.state()
    lost = [] if state["lost"] == 0 else [f"expected lost = 0, got {state['lost']} (failed: {state['failed']})"]
    return lost + list_problems(sent_paths, listed) + whole_problems(dashboard, listed, sample)
