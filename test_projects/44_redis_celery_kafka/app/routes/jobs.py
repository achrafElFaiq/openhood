from celery import chain
from fastapi import APIRouter

from app.worker.celery_app import celery_app
from app.worker.tasks import purge_cdn, transcode

router = APIRouter(prefix="/jobs")


def publication(video_id: str):
    return chain(transcode.s(video_id, "1080p"), purge_cdn.s())


@router.post("/transcode/{video_id}", status_code=202)
def start_transcode(video_id: str):
    job = transcode.delay(video_id)
    return {"job": str(job.id)}


@router.post("/publish/{video_id}", status_code=202)
def start_publication(video_id: str):
    publication(video_id).apply_async(countdown=5)
    return {"status": "scheduled"}


@router.get("/{job_id}")
def job_result(job_id: str):
    return {"result": celery_app.AsyncResult(job_id).get(timeout=2)}
