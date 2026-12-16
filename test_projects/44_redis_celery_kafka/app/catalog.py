from app.cache import cached

VIDEOS = {"intro_to_go": {"seconds": 320}, "street_food": {"seconds": 910}}


@cached("video", ttl=300)
async def load_video(video_id: str) -> dict | None:
    return VIDEOS.get(video_id)
