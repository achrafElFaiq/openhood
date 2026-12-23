from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app import events
from app.cache import forget
from app.catalog import load_video
from app.limits import rate_limit
from app.worker.tasks import make_title

router = APIRouter(prefix="/videos", dependencies=[Depends(rate_limit)])


@router.get("/{video_id}")
async def watch(video_id: str, background: BackgroundTasks):
    video = await load_video(video_id)
    if video is None:
        raise HTTPException(404)
    background.add_task(events.publish, "viewed", {"video": video_id})
    return video


@router.get("/{video_id}/title")
def suggested_title(video_id: str):
    return {"title": make_title.apply(args=[video_id]).get()}


@router.delete("/cache", status_code=204)
async def clear_cache():
    await forget("video")
