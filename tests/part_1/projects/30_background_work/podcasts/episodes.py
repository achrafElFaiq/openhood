import asyncio

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from podcasts.jobs.audio import duration
from podcasts.jobs.notify import email_author
from podcasts.jobs.pipeline import process
from podcasts.state import jobs, keep

router = APIRouter(prefix="/episodes")


class Upload(BaseModel):
    path: str


class Publication(BaseModel):
    author: str


async def write_audit(action: str, episode_id: str) -> None:
    with open("/tmp/podcasts-audit.log", "a") as log:
        log.write(f"{action} {episode_id}\n")


@router.post("/{episode_id}/process", status_code=202)
async def start_processing(episode_id: str, upload: Upload):
    seconds = await run_in_threadpool(duration, upload.path)
    keep(asyncio.create_task(process(episode_id, upload.path)))
    return {"episode": episode_id, "seconds": seconds}


@router.get("/{episode_id}/status")
async def status(episode_id: str):
    state = jobs.get(episode_id)
    if state is None:
        raise HTTPException(404)
    return {"status": state}


@router.post("/{episode_id}/publish")
def publish(episode_id: str, publication: Publication, background: BackgroundTasks):
    background.add_task(email_author, publication.author, episode_id)
    background.add_task(write_audit, action="publish", episode_id=episode_id)
    return {"published": episode_id}


@router.delete("/{episode_id}")
def remove(episode_id: str):
    jobs.pop(episode_id, None)
    return JSONResponse({"removed": episode_id}, background=BackgroundTask(write_audit, "remove", episode_id))
