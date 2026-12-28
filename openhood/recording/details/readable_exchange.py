"""The bytes sent or received, as a text to read."""

from __future__ import annotations

import json
import re
import zlib

from .hide_secrets import MASK, hide, is_secret_name

MAX_TEXT = 256_000
_HIDDEN_HEADERS = {"authorization", "proxy-authorization", "cookie", "set-cookie"}
_FIRST_LINE_OF_HTTP = re.compile(rb"(HTTP/\d[\d.]* \d{3}|[A-Z]+ \S+ HTTP/\d)")


def readable(raw: bytes) -> str:
    """HTTP: its first line, its headers and its body, unzipped and laid out when it is JSON. Other text as it is. Secrets are hidden."""
    if not raw:
        return ""
    head, end_of_head, body = raw.partition(b"\r\n\r\n")
    is_http = end_of_head and _FIRST_LINE_OF_HTTP.match(head)
    text = hide(_http(head, body) if is_http else _body(_without_redis_password(raw)))
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + f"\n… {len(text) - MAX_TEXT:,} more characters"


def _http(head: bytes, body: bytes) -> str:
    first_line, *lines = head.decode("latin-1").split("\r\n")
    headers = [(name.strip(), value.strip()) for name, _, value in (line.partition(":") for line in lines)]
    by_name = {name.lower(): value for name, value in headers}
    if "chunked" in by_name.get("transfer-encoding", ""):
        body = _join_chunks(body)
    if any(method in by_name.get("content-encoding", "") for method in ("gzip", "deflate")):
        body = _unzip(body)
    shown = [f"{name}: {MASK if name.lower() in _HIDDEN_HEADERS or is_secret_name(name) else value}" for name, value in headers]
    return "\n".join([first_line, *shown]) + "\n\n" + _body(body)


def _unzip(body: bytes) -> bytes:
    try:
        return zlib.decompressobj(47).decompress(body, 4 * MAX_TEXT)      # its end may not have been kept
    except zlib.error:
        return body


def _join_chunks(body: bytes) -> bytes:
    """Each chunk comes after a line that gives its size, in hexadecimal. The last one is empty."""
    joined = bytearray()
    while body:
        size, _, rest = body.partition(b"\r\n")
        try:
            length = int(size.split(b";")[0], 16)
        except ValueError:
            return bytes(joined) + body
        if length == 0:
            break
        joined += rest[:length]
        body = rest[length + 2:]
    return bytes(joined)


def _without_redis_password(raw: bytes) -> bytes:
    """Redis: what follows AUTH, alone or inside HELLO, is one password, or a user and a password."""
    if raw[:1] != b"*":
        return raw
    kept, position = bytearray(), 0
    for auth in re.finditer(rb"(?i)\$4\r\nAUTH\r\n", raw):
        if auth.start() < position:
            continue
        kept += raw[position:auth.end()]
        position = auth.end()
        for _ in range(2):
            if not (length := re.match(rb"\$(\d+)\r\n", raw[position:position + 32])):
                break
            position += length.end() + int(length[1]) + 2
            kept += "$•••\r\n•••\r\n".encode()
    return bytes(kept + raw[position:])


def _body(body: bytes) -> str:
    text = _text(body)
    if text is None or sum(character < " " and character not in "\n\r\t" for character in text[:2000]) > 20:
        return f"{len(body):,} bytes, not text"
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text


def _text(body: bytes) -> str | None:
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError as error:
        was_cut = error.start and error.start >= len(body) - 3   # in the middle of its last character
        return body[:error.start].decode("utf-8") if was_cut else None
