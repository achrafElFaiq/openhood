"""Bookmarks: save links, the page title is filled in afterwards."""
import os
import re
import sqlite3

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

DB_PATH = os.getenv("BOOKMARKS_DB", "bookmarks.db")

app = FastAPI(title="Bookmarks")


class BookmarkIn(BaseModel):
    url: str
    tag: str = "unsorted"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("create table if not exists bookmarks (id integer primary key, url text, tag text, title text)")
    return conn


def find_bookmark(bookmark_id: int) -> dict:
    with connect() as conn:
        row = conn.execute("select * from bookmarks where id = ?", (bookmark_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return dict(row)


def extract_title(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    return match.group(1).strip() if match else ""


def download_page(url: str) -> str:
    response = httpx.get(url, follow_redirects=True, timeout=5)
    response.raise_for_status()
    return response.text


def fill_title(bookmark_id: int, url: str) -> None:
    title = extract_title(download_page(url))
    with connect() as conn:
        conn.execute("update bookmarks set title = ? where id = ?", (title, bookmark_id))


@app.get("/")
def index():
    return {"name": "bookmarks", "version": 1}


@app.get("/bookmarks")
def list_bookmarks(tag: str | None = None):
    query, params = "select * from bookmarks", ()
    if tag:
        query, params = query + " where tag = ?", (tag,)
    with connect() as conn:
        return [dict(row) for row in conn.execute(query, params)]


@app.post("/bookmarks", status_code=201)
def create_bookmark(payload: BookmarkIn, background: BackgroundTasks):
    with connect() as conn:
        cursor = conn.execute("insert into bookmarks (url, tag) values (?, ?)", (payload.url, payload.tag))
    background.add_task(fill_title, cursor.lastrowid, payload.url)
    return {"id": cursor.lastrowid}


@app.get("/bookmarks/{bookmark_id}")
def get_bookmark(bookmark_id: int):
    return find_bookmark(bookmark_id)


@app.delete("/bookmarks/{bookmark_id}", status_code=204)
def delete_bookmark(bookmark_id: int):
    find_bookmark(bookmark_id)
    with connect() as conn:
        conn.execute("delete from bookmarks where id = ?", (bookmark_id,))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, port=8000)
