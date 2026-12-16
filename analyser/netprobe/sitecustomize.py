"""Loaded at start-up of the analysed program (this folder is put first on PYTHONPATH). Records, without changing
what the program does:
  - every call made from a line of the project (to know which call sites ran),
  - every network operation (socket connect/send, DNS lookup) with the project lines on the stack when it happened.
Written as JSON to $NETPROBE_OUT/<pid>.json when the program exits.
"""
import atexit, json, os, sys, threading

_ROOT = os.path.realpath(os.environ.get("NETPROBE_ROOT", ""))
_OUT = os.environ.get("NETPROBE_OUT", "")
_SKIP = ("/.venv", "/site-packages/", "/venv/", "/.tox/")
_NET_METHODS = {"connect", "connect_ex", "send", "sendall", "sendto", "sendmsg", "sendfile"}
_NET_AUDIT = {"socket.connect", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo", "socket.gethostbyname"}

if _ROOT and _OUT:
    import socket as _socket_mod
    _SOCK_TYPES = (_socket_mod.socket,)
    try:
        import _socket
        _SOCK_TYPES += (_socket.socket,)
    except Exception:
        pass
    _mine: dict = {}
    _ran: set = set()                # (file, line) of project lines that made a call to something outside the project
    _io: list = []
    _lock = threading.Lock()
    import contextvars
    # the last project line that called outside the project, in this task/thread; asyncio copies it into the tasks
    # and callbacks it starts, so work done there (connections made by a library's own tasks) is still attributed
    _site = contextvars.ContextVar("netprobe_site", default=None)

    def _is_mine(code) -> bool:
        r = _mine.get(code)
        if r is None:
            f = os.path.realpath(os.path.abspath(code.co_filename)) if not code.co_filename.startswith("<") else ""
            r = _mine[code] = f.startswith(_ROOT + os.sep) and not any(s in f for s in _SKIP)
        return r

    def _stack(frame):
        out = []
        while frame is not None:
            if _is_mine(frame.f_code):
                out.append([os.path.relpath(os.path.realpath(os.path.abspath(frame.f_code.co_filename)), _ROOT), frame.f_lineno, frame.f_code.co_qualname])
            frame = frame.f_back
        return out

    def _record(kind, detail, frame):
        st = _stack(frame)
        via = None
        if not st and _site.get() is not None:
            st, via = [list(_site.get())], "task context"
        if os.environ.get("NETPROBE_DEBUG") and not st:
            f, raw = frame, []
            while f is not None and len(raw) < 40:
                raw.append(f"{f.f_code.co_filename}:{f.f_lineno}:{f.f_code.co_name}")
                f = f.f_back
            detail = (detail or "") + " RAW " + " | ".join(raw)
        with _lock:
            if len(_io) < 20000:
                _io.append({"kind": kind, "detail": detail, "stack": st, "via": via})

    import stat as _stat
    _peer_of: dict = {}

    def _inet_peer(fd):
        """host:port if fd is an internet socket (not a pipe, file or AF_UNIX pair), else None."""
        try:
            if not _stat.S_ISSOCK(os.fstat(fd).st_mode):
                return None
            s = _socket_mod.socket(fileno=os.dup(fd))
            try:
                if s.family not in (_socket_mod.AF_INET, _socket_mod.AF_INET6):
                    return None
                try:
                    p = s.getpeername()
                    return f"{p[0]}:{p[1]}"
                except OSError:
                    return "not connected yet"
            finally:
                s.close()
        except Exception:
            return None

    def _prof(frame, event, arg):
        if event == "call" and frame.f_code.co_name in ("register", "modify") and frame.f_code.co_filename.endswith("selectors.py"):
            # waiting for a socket to be readable/writable: how C drivers (libpq…) talk, seen from Python
            fo = frame.f_locals.get("fileobj")
            try:
                fd = fo if isinstance(fo, int) else fo.fileno()
            except Exception:
                fd = None
            peer = _inet_peer(fd) if fd is not None else None
            if peer:
                _record("socket.wait", peer, frame)
        if event == "call":
            caller = frame.f_back
            if caller is not None and _is_mine(caller.f_code) and not _is_mine(frame.f_code):
                _ran.add((caller.f_code.co_filename, caller.f_lineno))
                _site.set((os.path.relpath(os.path.realpath(os.path.abspath(caller.f_code.co_filename)), _ROOT), caller.f_lineno, caller.f_code.co_qualname))
        elif event == "c_call":
            if _is_mine(frame.f_code):
                _ran.add((frame.f_code.co_filename, frame.f_lineno))
                _site.set((os.path.relpath(os.path.realpath(os.path.abspath(frame.f_code.co_filename)), _ROOT), frame.f_lineno, frame.f_code.co_qualname))
            if getattr(arg, "__name__", "") in _NET_METHODS and isinstance(getattr(arg, "__self__", None), _SOCK_TYPES):
                try:
                    peer = arg.__self__.getpeername() if arg.__name__ != "connect" else None
                except Exception:
                    peer = None
                _record("socket." + arg.__name__, str(peer) if peer else None, frame)

    def _audit(event, args):
        if event in _NET_AUDIT:
            try:
                detail = str(args[1] if event == "socket.connect" else args[0])[:200]
            except Exception:
                detail = None
            _record(event, detail, sys._getframe(1))

    def _dump():
        sys.setprofile(None)
        try:
            os.makedirs(_OUT, exist_ok=True)
            with open(os.path.join(_OUT, f"{os.getpid()}.json"), "w") as fh:
                json.dump({"argv": sys.argv, "ran": [[os.path.relpath(os.path.realpath(os.path.abspath(f)), _ROOT), l] for f, l in _ran], "io": _io}, fh)
        except Exception:
            pass

    sys.addaudithook(_audit)
    sys.setprofile(_prof)
    threading.setprofile_all_threads(_prof) if hasattr(threading, "setprofile_all_threads") else threading.setprofile(_prof)
    atexit.register(_dump)
