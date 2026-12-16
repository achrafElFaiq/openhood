from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..deps import Connection, CurrentUser, Page, SortOrder, require_scope, verify_api_key
from ..quota import quota

router = APIRouter(tags=["documents"], dependencies=[Depends(verify_api_key)])


def fetch_document(document_id: int, connection: Connection) -> dict:
    row = connection.execute("select id, title from documents where id = %s", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such document")
    return {"id": row[0], "title": row[1]}


Document = Annotated[dict, Depends(fetch_document)]


@router.get("/")
def list_documents(user: CurrentUser, connection: Connection, page: Page, order: Annotated[SortOrder, Depends()]):
    rows = connection.execute(
        f"select id, title from documents where owner = %s order by {order.sql()} limit %s offset %s",
        (user.name, page.size, page.offset),
    ).fetchall()
    return [{"id": row[0], "title": row[1]} for row in rows]


@router.get("/{document_id}")
def read_document(document: Document, user: CurrentUser):
    return {**document, "reader": user.name}


@router.delete("/{document_id}", dependencies=[Depends(require_scope("write"))])
def delete_document(document: Document, connection: Connection):
    with connection.transaction():
        connection.execute("delete from documents where id = %s", (document["id"],))
    return {"deleted": document["id"]}


@router.post("/{document_id}/copies")
def copy_document(document: Document, left: Annotated[int, Depends(quota.reserve)]):
    return {"copied": document["title"], "left": left}
