from typing import Annotated, List, Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

router = APIRouter(tags=["uploads"])


class Album(BaseModel):
    title: str
    cover: UploadFile
    tags: list[str] = []


@router.post("/photos")
async def add_photo(file: UploadFile, caption: str = Form("", max_length=80), rating: Optional[int] = Form(None)):
    return file.filename


@router.post("/photos/batch")
async def add_photos(files: List[UploadFile], album: Annotated[str, Form(alias="album-name")]):
    return len(files)


@router.put("/photos/{photo_id}/raw")
def replace(photo_id: int, content: Annotated[bytes, File()], thumbnail: UploadFile | None = None):
    return len(content)


@router.post("/albums")
def add_album(album: Annotated[Album, Form(media_type="multipart/form-data")]):
    return album.title


@router.post("/search")
def search(words: Annotated[str, Form()], exact: Annotated[bool, Form()] = False, page: int = 1):
    return words


@router.post("/comments")
def comment(text: str = Form(media_type="multipart/form-data")):
    return text
