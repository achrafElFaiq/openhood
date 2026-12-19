"""Writes big app: LAYERS layers of WIDTH functions, each calls 3 of the next layer, plus a 60-deep chain and a 120-wide fan."""
import sys
L, W = 8, 50
o = ["def leaf(x):\n    return x\n"]
for l in reversed(range(L)):
    for w in range(W):
        nxt = [f"f{l+1}_{(w*3+k)%W}" for k in range(3)] if l < L-1 else ["leaf"]
        # only first visit per request goes further down: keeps the number of calls small
        o.append(f"def f{l}_{w}(seen):\n    if (({l}, {w})) in seen: return 0\n    seen.add(({l}, {w}))\n    return " +
                 (" + ".join(f"{n}(seen)" for n in nxt) if l < L-1 else "leaf(1)") + "\n")
for d in reversed(range(60)):
    o.append(f"def deep{d}(x):\n    return " + (f"deep{d+1}(x) + 1" if d < 59 else "x") + "\n")
for w in range(120): o.append(f"def wide{w}(x):\n    return x + {w}\n")
open("many.py", "w").write("\n".join(o))
open("main.py", "w").write(f'''import os
from fastapi import FastAPI
import many
app = FastAPI(title="Big")

@app.get("/grid")
def grid():
    seen = set()
    total = sum([{", ".join(f"many.f0_{w}(seen)" for w in range(W))}])
    return {{"total": total, "functions": len(seen)}}

@app.get("/deep")
def deep():
    return {{"v": many.deep0(0)}}

@app.get("/wide")
def wide():
    return {{"v": sum([{", ".join(f"many.wide{w}(1)" for w in range(120))}])}}

@app.get("/big-answer")
def big_answer():
    return [{{"i": i, "text": "word " * 20}} for i in range(3000)]
''' + "\n".join(f'''
@app.get("/bulk/r{i}", tags=["bulk {i//25}"])
def bulk{i}():
    return {{"i": {i}}}
''' for i in range(150)) + '''
if os.environ.get("WITH_OPENHOOD") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH_PORT"]))
''')
