"""Stand-in DB driver: bytes go through the system C send()/recv() via ctypes on the socket fd."""
import ctypes, ctypes.util, socket, threading
libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
libc.send.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int]
libc.recv.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
class CConn:
    def __init__(self, port, host="127.0.0.1"):
        self._s = socket.create_connection((host, port)); self.port = port
        self._lock = threading.Lock()
    def fileno(self): return self._s.fileno()
    def query(self, payload: bytes) -> bytes:
        with self._lock:
            fd = self._s.fileno()
            n = libc.send(fd, payload, len(payload), 0)
            if n != len(payload): raise OSError("send")
            buf = ctypes.create_string_buffer(65536)
            want = len(payload) + 4; got = b""
            while len(got) < want:
                r = libc.recv(fd, buf, 65536, 0)
                if r <= 0: raise OSError("recv")
                got += buf.raw[:r]
            return got
    def close(self): self._s.close()
