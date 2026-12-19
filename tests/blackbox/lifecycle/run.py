import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import httpx
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:19220"
DASH = "http://127.0.0.1:19221/api/"
# Wire path, expected status, ordered fixture call starts (including repeats).
CASES = [
    ("/v1/nested/7", 200, "gate replacement nested release"),
    ("/auth", 401, "gate authenticate"),
    ("/early", 403, "gate"),
    ("/validate", 200, "gate positive validate_item"),
    ("/validate", 422, "gate positive"),
    ("/fault/catch", 200, "gate fault"),
    ("/fault/again", 409, "gate fault translate"),
    ("/parallel", 200, "gate parallel branch branch"),
    ("/queue", 200, "gate enqueue later"),
    ("/stream", 200, "gate stream chunks cleanup"),
    ("/state", 200, "gate state"),
    ("/socket", 101, "socket_session echo echo"),
    ("/form", 200, "gate submit"),
    ("/upload", 200, "gate upload"),
]
ERRORS = {401: "HTTPException", 422: "ValueError", 409: "FixtureFault"}
# Cancellation completion/status, WS status and post-response attribution
# have no explicit contract. Caught FixtureFault must still be visible.
OPTIONAL = {"cleanup", "later"}


@contextmanager
def server(enabled):
    for port in (19220, 19221):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", port))
    data = ROOT / (".data-" + uuid.uuid4().hex)
    data.mkdir()
    try:
        env = dict(os.environ, OPENHOOD_DATA=str(data), INSTRUMENT=enabled)
        proc = subprocess.Popen(
            [sys.executable, "-B", "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
             "--port", "19220", "--timeout-graceful-shutdown", "2"],
            cwd=ROOT / "fixture", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError("startup " + enabled)
                try:
                    with socket.create_connection(("127.0.0.1", 19220), .2):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError()
            yield
        finally:
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    finally:
        shutil.rmtree(data)


def exercise(client, path, status):
    if path == "/socket":
        with connect("ws://127.0.0.1:19220/socket", proxy=None, open_timeout=4) as ws:
            replies = []
            for text in ("alpha", "beta"):
                ws.send(text)
                replies.append(ws.recv(timeout=4))
            return [101, replies]
    if path == "/stream":
        with client.stream("GET", path) as r:
            return [r.status_code, next(r.iter_lines())]
    if path == "/validate":
        r = client.post(path, json={"n": 2 if status == 200 else -1})
    elif path == "/form":
        r = client.post(path, data={"note": "blue sky"})
    elif path == "/upload":
        r = client.post(path, files={"blob": ("tiny.txt", b"abc")})
    else:
        r = client.get(path)
    return [r.status_code, r.json(), r.headers.get("content-type")]


results = {}


def check(key, expected, actual, unspecified=False):
    status = "unspecified" if unspecified else "pass" if expected == actual else "fail"
    results[key] = dict(expected=expected, actual=actual, status=status)
    if status != "pass":
        print(key, expected, actual, status)


def drive(c):
    for path, status, _ in CASES:
        try:
            response = exercise(c, path, status)
        except Exception as exc:
            response = [type(exc).__name__]
        if path in ("/stream", "/queue"):
            time.sleep(.6)
        yield response


def inspect_run(c, case, row):
    path, status, events = case
    key = f"{path}:{status} "
    saved = c.get(DASH + "saved", params={"id": row["id"]}).raise_for_status().json()
    run = saved["run"]
    check(key+"status", [status]*2, [row["status"], run["status"]], path in ("/stream", "/socket"))
    method = "WEBSOCKET" if path == "/socket" else "POST" if path in ("/form", "/upload", "/validate") else "GET"
    route = {"/v1/nested/7": "/v1/nested/{number}", "/fault/catch": "/fault/{mode}",
             "/fault/again": "/fault/{mode}"}.get(path, path)
    check(key+"route", [method, route], [row["method"], row["route"]])
    calls = sorted(saved["calls"], key=lambda a: a["step"])
    names = [a["qualname"].split(".")[-1] for a in calls]
    check(key+"calls", [n for n in events.split() if n not in OPTIONAL],
          [n for n in names if n not in OPTIONAL and not n.startswith("<")])
    for n in OPTIONAL.intersection(events.split()):
        check(key+n, 1, names.count(n), True)
    if path == "/parallel":
        branches = [a for a in calls if a["qualname"] == "branch"]
        orders = [a["order_no"] for a in branches]
        check(key+"overlap", True, len(orders) == 2 and orders[0] is not None and orders[0] == orders[1])
    if path == "/v1/nested/7":
        check(key+"yield", [1], [a["items"] for a in calls if a["qualname"] == "replacement"])
    if path == "/socket":
        check(key+"label", "Messages", row["input_label"])
    if path in ("/form", "/upload"):
        check(key+"label", "Form" if path == "/form" else "File", row["input_label"], path == "/upload")
    error = "FixtureFault" if path.startswith("/fault") else ERRORS.get(status)
    if error:
        errors = saved["errors"]
        classes = [e["exception"].split(".")[-1] for e in errors]
        check(key+"error", [error], [name for name in classes if name == error] or classes)
        if path == "/fault/catch":
            steps = {a["step"]: a["qualname"] for a in calls}
            check(key+"caught", ["fault"], [steps.get(e["caught_step"]) for e in errors
                                            if e["exception"].endswith(error)])


def main():
    with server("no"), httpx.Client(base_url=BASE, trust_env=False) as c:
        control = list(drive(c))
    with server("yes"), httpx.Client(base_url=BASE, trust_env=False, timeout=10) as c:
        for _ in range(150):
            try:
                live = c.get(DASH+"live")
                if live.status_code == 200:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(1)
        else:
            raise TimeoutError()
        check("live", True, live.json()["live"])
        check("nested schema", True, "/v1/nested/{number}" in live.json()["openapi"]["paths"])
        for (path, status, _), expected, actual in zip(CASES, control, drive(c)):
            if expected[0] != status or (path == "/state" and expected[1] != [True, True]):
                raise RuntimeError("invalid control")
            check(f"{path}:{status} response", expected, actual)
        for _ in range(25):
            time.sleep(.2)
            rows = c.get(DASH+"runs").raise_for_status().json()["runs"]
            if len(rows) >= len(CASES):
                break
        expected_counts = Counter(x[0] for x in CASES)
        observed_counts = Counter(r["path"] for r in rows)
        for path in sorted(expected_counts.keys() | observed_counts.keys()):
            check(path+" rows", expected_counts[path], observed_counts[path])
        pending = list(reversed(rows))
        for case in CASES:
            row = next((r for r in pending if r["path"] == case[0]), None)
            if row is not None:
                pending.remove(row)
                inspect_run(c, case, row)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        check("harness", "complete", type(exc).__name__)
    counts = Counter(r["status"] for r in results.values())
    (ROOT/"results.json").write_text(json.dumps(results, separators=(",", ":"))+"\n")
    print(dict(counts))
    sys.exit(int(bool(counts["fail"])))
