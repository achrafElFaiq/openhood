import os, time, asyncio, urllib.request

OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({})).open      # no proxy lookup: it crashes forked processes on macOS

def truth(kind, n):
    """The app's own log: what really ran, in which process."""
    with open(os.environ["TRUTH"], "a") as f:
        f.write(f"{kind} {n} {os.getpid()}\n")

def price(n: int) -> int:
    return n * 3

async def slow_step(n: int) -> int:
    await asyncio.sleep(0.05)
    return n + 1

def call_upstream(n: int) -> str:
    url = os.environ["UPSTREAM"] + f"/up/{n}"
    with OPEN(url, timeout=10) as r:
        return r.read().decode()

def explode(n: int):
    raise ValueError(f"boom {n}")

async def tokens(n: int, gap: float):
    for i in range(n):
        yield f"tok{i} "
        await asyncio.sleep(gap)

def answer_to(text: str) -> str:
    return text.upper()
