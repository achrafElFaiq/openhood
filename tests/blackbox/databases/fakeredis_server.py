"""Small RESP2/RESP3 server. Not Redis: only what the tests use. Logs every command as JSON lines.
usage: fakeredis_server.py PORT LOGFILE [PASSWORD]"""
import asyncio, json, sys, time
PORT, LOG = int(sys.argv[1]), open(sys.argv[2], "a", buffering=1)
PW = sys.argv[3] if len(sys.argv) > 3 else None
DB, SUBS = {}, {}
class Err(Exception): pass
class Simple(str): pass
def enc(v, p):
    if v is None: return b"_\r\n" if p == 3 else b"$-1\r\n"
    if isinstance(v, Err): return b"-" + str(v).encode() + b"\r\n"
    if isinstance(v, Simple): return b"+" + v.encode() + b"\r\n"
    if isinstance(v, int): return b":%d\r\n" % v
    if isinstance(v, str): v = v.encode()
    if isinstance(v, bytes): return b"$%d\r\n" % len(v) + v + b"\r\n"
    if isinstance(v, dict):
        if p == 3: return b"%%%d\r\n" % len(v) + b"".join(enc(k, p) + enc(x, p) for k, x in v.items())
        v = [y for kv in v.items() for y in kv]
    return b"*%d\r\n" % len(v) + b"".join(enc(x, p) for x in v)
OK = Simple("OK")
async def run(c, a):
    n = a[0].upper().decode(); k = a[1] if len(a) > 1 else None
    if n == "PING": return Simple("PONG")
    if n == "ECHO": return k
    if n in ("CLIENT", "EXPIRE", "SELECT"):
        if n == "CLIENT" and k.upper() not in (b"SETINFO", b"SETNAME"): return Err("ERR unknown subcommand")
        return 1 if n == "EXPIRE" else OK
    if n == "SET":
        o = [x.upper() for x in a[3:]]
        if b"NX" in o and k in DB: return None
        DB[k] = a[2]; return OK
    if n == "GET":
        v = DB.get(k)
        return Err("WRONGTYPE Operation against a key holding the wrong kind of value") if isinstance(v, (dict, list)) else v
    if n == "MGET": return [DB.get(x) for x in a[1:]]
    if n == "DEL": return sum(DB.pop(x, None) is not None for x in a[1:])
    if n in ("INCR", "INCRBY"):
        DB[k] = b"%d" % (int(DB.get(k, 0)) + (int(a[2]) if n == "INCRBY" else 1)); return int(DB[k])
    if n == "HSET":
        h = DB.setdefault(k, {}); new = len(set(a[2::2]) - set(h)); h.update(zip(a[2::2], a[3::2])); return new
    if n == "HGETALL": return dict(DB.get(k, {}))
    if n == "RPUSH": DB.setdefault(k, []).extend(a[2:]); return len(DB[k])
    if n == "LRANGE": return list(DB.get(k, []))
    if n == "BLPOP":
        end = time.time() + float(a[-1])
        while time.time() < end:
            if DB.get(k): return [k, DB[k].pop(0)]
            await asyncio.sleep(.01)
        return None
    if n == "FLUSHALL": DB.clear(); return OK
    if n == "PUBLISH":
        for w, p in SUBS.get(k, []):
            w.write((b">3\r\n" if p == 3 else b"*3\r\n") + enc("message", p) + enc(k, p) + enc(a[2], p))
        return len(SUBS.get(k, []))
    return Err(f"ERR unknown command '{n}'")
N = 0
async def client(r, w):
    global N; N += 1; c = {"id": N, "p": 2, "auth": PW is None, "multi": None}
    try:
        while line := await r.readline():
            a = []
            for _ in range(int(line[1:])):
                ln = int((await r.readline())[1:]); a.append((await r.readexactly(ln + 2))[:-2])
            LOG.write(json.dumps({"t": time.time(), "c": c["id"], "cmd": [x.decode("utf8", "replace")[:200] for x in a]}) + "\n")
            n = a[0].upper()
            if n == b"HELLO":
                if b"AUTH" in a: c["auth"] = a[a.index(b"AUTH") + 2].decode() == PW
                if not c["auth"]: res = Err("NOAUTH HELLO must be called with the client already authenticated")
                else:
                    c["p"] = int(a[1]); res = {"server": "redis", "version": "7.4.0", "proto": c["p"], "id": c["id"], "mode": "standalone", "role": "master", "modules": []}
            elif n == b"AUTH":
                c["auth"] = a[-1].decode() == PW; res = OK if c["auth"] else Err("WRONGPASS invalid username-password pair")
            elif not c["auth"]: res = Err("NOAUTH Authentication required.")
            elif n in (b"SUBSCRIBE", b"UNSUBSCRIBE"):
                for i, ch in enumerate(a[1:] or [None]):
                    l = SUBS.setdefault(ch, [])
                    if n == b"SUBSCRIBE": l.append((w, c["p"]))
                    else: SUBS[ch] = [x for x in l if x[0] is not w]
                    w.write((b">3\r\n" if c["p"] == 3 else b"*3\r\n") + enc(n.decode().lower(), c["p"]) + enc(ch, c["p"]) + enc(i + (n == b"SUBSCRIBE"), c["p"]))
                await w.drain(); continue
            elif n == b"MULTI": c["multi"] = []; res = OK
            elif n == b"EXEC": q, c["multi"] = c["multi"], None; res = [await run(c, x) for x in q]
            elif c["multi"] is not None: c["multi"].append(a); res = Simple("QUEUED")
            else: res = await run(c, a)
            w.write(enc(res, c["p"])); await w.drain()
    except (ConnectionError, asyncio.IncompleteReadError): pass
    finally:
        for ch in SUBS: SUBS[ch] = [x for x in SUBS[ch] if x[0] is not w]
        w.close()
async def main():
    async with await asyncio.start_server(client, "127.0.0.1", PORT) as s: await s.serve_forever()
asyncio.run(main())
