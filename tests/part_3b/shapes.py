"""Requests of many shapes for the project 01_shapes, and what must be saved of each: written by hand."""
import json
from dataclasses import dataclass

FORM = [("Content-Type", "application/x-www-form-urlencoded")]
JSON = [("Content-Type", "application/json")]
FILE = [("Content-Type", "multipart/form-data; boundary=edge")]
UPLOADED = b'--edge\r\nContent-Disposition: form-data; name="file"; filename="a.txt"\r\nContent-Type: text/plain\r\n\r\nhello\r\n--edge--\r\n'


@dataclass
class Shape:
    route: str
    path: str = ""
    method: str = "GET"
    query: str = ""
    headers: tuple = ()
    body: bytes = b""
    status: int = 200
    input: dict | None = None  # None: not compared
    calls: int = 1

    def __post_init__(self):
        self.path = self.path or self.route

    @property
    def url(self):
        return f"{self.path}?{self.query}" if self.query else self.path


SHAPES = {
    "query": Shape("/books/{id}", "/books/3", query="copies=2", input={"path": {"id": "3"}, "query": {"copies": "2"}}, calls=3),
    "encoded_query": Shape("/search", query="q=a%20b%26c&tag=%C3%A9", input={"query": {"q": "a b&c", "tag": "é"}}),
    "json": Shape("/orders", method="POST", headers=JSON, body=b'{"numbers": [1, 2, 3], "note": null, "deep": {"a": [true, 1.5]}}', status=201,
                  input={"body": {"numbers": [1, 2, 3], "note": None, "deep": {"a": [True, 1.5]}}}, calls=2),
    "form": Shape("/form", method="POST", headers=FORM, body=b"name=ada&city=paris", input={"body": {"name": "ada", "city": "paris"}}),
    "upload": Shape("/upload", method="POST", headers=FILE, body=UPLOADED),
    "stream": Shape("/stream", calls=2),
    "head": Shape("/page", method="HEAD", calls=2),
    "no_content": Shape("/books/{id}", "/books/7", method="DELETE", status=204, input={"path": {"id": "7"}}),
    "crash": Shape("/crash", status=500, calls=2),
    "caught_error": Shape("/forgiven", calls=3),
    "http_error": Shape("/missing", status=404),
    "refused": Shape("/books/{id}", "/books/seven", status=422, input={"path": {"id": "seven"}}, calls=0),
    "background": Shape("/signup", method="POST", calls=2),
    "together": Shape("/together", calls=4),
    "dependency": Shape("/shop", calls=2),
}


def expected_fields(shape, answer=None, source="http"):
    fields = {"method": shape.method, "route": shape.route, "path": shape.path, "status": shape.status, "source": source, "stopped": 0, "dropped": 0}
    if answer and shape.method != "HEAD" and shape.status != 204:
        fields |= {"output_size": len(answer.body), "output_type": dict(answer.headers).get("content-type")}
    return fields


def input_of(saved):
    return json.loads(saved["run"]["input"]) if saved["run"]["input"] else None
