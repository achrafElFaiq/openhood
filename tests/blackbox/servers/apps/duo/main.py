"""Two apps served by one process, on two ports, plus one mounted inside the first"""
import os, asyncio, uvicorn
from fastapi import FastAPI
one, two, inner = FastAPI(), FastAPI(), FastAPI()
def a1(): return "one"
def b2(): return "two"
@one.get("/who/{n}")
def who_one(n: int): return {"app": a1(), "n": n}
@two.get("/who/{n}")
def who_two(n: int): return {"app": b2(), "n": n}
@inner.get("/deep/{n}")
def deep(n: int): return {"deep": b2(), "n": n}
one.mount("/in", inner)
if os.environ.get("USE_OPENHOOD", "1") == "1":
    from openhood import openhood
    openhood(one, port=int(os.environ["DASH"])); openhood(two, port=int(os.environ["DASH"]) + 1)
async def main():
    s = [uvicorn.Server(uvicorn.Config(a, host="127.0.0.1", port=int(os.environ["P"]) + i)) for i, a in enumerate((one, two))]
    await asyncio.gather(*(x.serve() for x in s))
if __name__ == "__main__": asyncio.run(main())
