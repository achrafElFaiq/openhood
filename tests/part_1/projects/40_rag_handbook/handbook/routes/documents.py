from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile

from handbook.answers import get_index
from handbook.chunking import split
from handbook.index import HandbookIndex
from handbook.ingest import ingest

router = APIRouter(prefix="/documents")


@router.post("", status_code=202)
async def upload_document(
    file: UploadFile, background: BackgroundTasks, index: HandbookIndex = Depends(get_index)
):
    text = (await file.read()).decode()
    background.add_task(ingest, index, file.filename, text)
    return {"queued": file.filename}


@router.post("/chunks")
async def preview_chunks(file: UploadFile):
    return {"chunks": split((await file.read()).decode())}
