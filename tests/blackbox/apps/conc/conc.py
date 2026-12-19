import os, time, random, threading, socket, queue
import httpx
from fastapi import FastAPI
from openhood import openhood
from cdriver import CConn

app = FastAPI()
FAKE = "http://127.0.0.1:9150"

def jitter():
    time.sleep(random.uniform(0.0, 0.02))

# (a) python networking
def py_httpx(i, s):
    jitter()
    r = httpx.post(FAKE + "/echo", json={"rid": f"{s}-{i}"})  # L:py_httpx
    return r.json()["echo_body"]

@app.get("/a/py")
def a_py(i: int, s: str):
    return {"b": py_httpx(i, s)}

def py_sock(i, s):
    jitter()
    k = socket.create_connection(("127.0.0.1", 9160 + i))  # L:py_sock_conn
    k.sendall(f"PS-{s}-{i}".encode())  # L:py_sock_send
    d = k.recv(1000)
    k.close()
    return d.decode()

@app.get("/a/sock")
def a_sock(i: int, s: str):
    return {"b": py_sock(i, s)}

ACLIENT = httpx.AsyncClient()
async def py_async(i, s):
    r = await ACLIENT.post(FAKE + "/slow", json={"rid": f"{s}-{i}"})  # L:py_async
    return r.json()["echo_body"]

@app.get("/a/async")
async def a_async(i: int, s: str):
    return {"b": await py_async(i, s)}

# (b) C level, own connection, port unique per request
def c_own(i, s):
    jitter()
    conn = CConn(9160 + i)  # L:c_conn
    out = conn.query(f"C-{s}-{i}".encode())  # L:c_query
    conn.close()
    return out.decode()

@app.get("/b/c")
def b_c(i: int, s: str):
    return {"b": c_own(i, s)}

# (c) shared pool
POOL = queue.Queue()
for p in (9185, 9186, 9187):
    POOL.put(CConn(p))

def c_pool(i, s):
    conn = POOL.get()
    try:
        jitter()
        out = conn.query(f"P-{s}-{i}".encode())  # L:c_pool
        return conn.port, out.decode()
    finally:
        POOL.put(conn)

@app.get("/c/pool")
def c_pool_route(i: int, s: str):
    port, out = c_pool(i, s)
    return {"port": port, "b": out}

# (e) very fast C calls: 10 tiny queries in a row on own conn
def c_fast(i, s):
    conn = CConn(9160 + i)  # L:fast_conn
    for k in range(10):
        conn.query(b"f")  # L:fast_q
    conn.close()
    return 10

@app.get("/e/fast")
def e_fast(i: int, s: str):
    return {"n": c_fast(i, s)}

# (f) two C calls in parallel threads inside one request
def par_one(i, s, out):
    conn = CConn(9160 + i)  # L:par1_conn
    out["one"] = conn.query(f"F1-{s}-{i}".encode()).decode()  # L:par1_q
    conn.close()

def par_two(i, s, out):
    conn = CConn(9120 + i)  # L:par2_conn
    out["two"] = conn.query(f"F2-{s}-{i}".encode()).decode()  # L:par2_q
    conn.close()

@app.get("/f/par")
def f_par(i: int, s: str):
    out = {}
    t1 = threading.Thread(target=par_one, args=(i, s, out))
    t2 = threading.Thread(target=par_two, args=(i, s, out))
    t1.start(); t2.start(); t1.join(); t2.join()
    return out

# (d) background traffic, started at import (outside any request)
def bg_loop_c():
    conn = CConn(9188)
    while True:
        conn.query(b"BG")  # L:bg_c
        time.sleep(0.002)

def bg_loop_py():
    k = socket.create_connection(("127.0.0.1", 9189))
    while True:
        k.sendall(b"BGPY")  # L:bg_py
        k.recv(100)
        time.sleep(0.002)

if os.environ.get("BG") == "1":
    threading.Thread(target=bg_loop_c, daemon=True).start()
    threading.Thread(target=bg_loop_py, daemon=True).start()

openhood(app, port=int(os.environ.get("DASH_PORT", "9107")))
