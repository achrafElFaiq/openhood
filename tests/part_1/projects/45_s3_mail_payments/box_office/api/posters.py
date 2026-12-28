from typing import Annotated

from fastapi import APIRouter, Depends, File

from box_office.infra.posters import FolderPosters, S3Posters

router = APIRouter()


@router.put("/{name}", status_code=204)
def upload_poster(name: str, data: Annotated[bytes, File()], store: Annotated[S3Posters, Depends(S3Posters)]):
    store.put_object(name, data)


@router.get("")
def list_posters(store: Annotated[S3Posters, Depends(S3Posters)]):
    return store.names()


@router.put("/drafts/{name}", status_code=204)
def upload_draft(name: str, data: Annotated[bytes, File()]):
    FolderPosters().put_object(name, data)


@router.get("/drafts")
def list_drafts():
    return FolderPosters().names()
