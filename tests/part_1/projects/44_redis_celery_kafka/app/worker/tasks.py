from pathlib import Path

import httpx

from app.worker.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3)
def transcode(self, video_id: str, preset: str = "720p") -> str:
    target = output_path(video_id, preset)
    Path(target).write_bytes(Path(f"/data/{video_id}.mp4").read_bytes())
    return target


@celery_app.task
def purge_cdn(path: str) -> None:
    httpx.post("http://cdn.test/purge", json={"path": path})


@celery_app.task
def make_title(video_id: str) -> str:
    return video_id.replace("_", " ").title()


def output_path(video_id: str, preset: str) -> str:
    return f"/data/{video_id}.{preset}.mp4"
