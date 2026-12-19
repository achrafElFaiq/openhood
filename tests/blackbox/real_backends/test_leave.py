"""A client that leaves before the end: is the run marked as stopped? (the comment of the `stopped` column in the saved file says so; the documentation only speaks of the dashboard)"""
from lib import *
from http.client import HTTPConnection
for n in (1, 2, 3):
    d = work("leave"); must_be_free(20342, 20343)
    a = subprocess.Popen([SHARED, "-B", "-m", "uvicorn", "leave_app:app", "--port", "20342", "--log-level", "warning"], cwd=HERE + "/small", env={**BASE, "OH_PORT": "20343", "OPENHOOD_DATA": d + "/oh_data"}, stdout=open(d + "/app.log", "w"), stderr=subprocess.STDOUT); procs.append(a); wait_port(20342, a); ready(20343)
    c = HTTPConnection("127.0.0.1", 20342); c.request("GET", "/stream"); r = c.getresponse(); r.readline(); time.sleep(.25); r.close(); c.close()
    s = socket.create_connection(("127.0.0.1", 20342)); s.sendall(b"GET /slow HTTP/1.1\r\nhost: x\r\n\r\n"); time.sleep(.2); s.close(); time.sleep(3)
    R, X = runs(20343, 2); print("     ", [(r["path"], r["status"], r["stopped"], r["duration_us"], r["output_label"]) for r in R])
    check(f"run {n}: a stream the client left after 3 of 20 items is marked stopped", 1, next(r["stopped"] for r in R if r["path"] == "/stream"), unspecified=True)
    stop(a)
finish("leave")
