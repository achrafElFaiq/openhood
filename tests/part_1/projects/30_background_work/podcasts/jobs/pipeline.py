import asyncio
import logging

from podcasts.jobs import audio, transcripts
from podcasts.state import mark

log = logging.getLogger("podcasts")


async def process(episode_id: str, path: str) -> None:
    mark(episode_id, "processing")
    results = await asyncio.gather(
        audio.encode_all(path),
        transcripts.describe(path),
        return_exceptions=True,
    )
    failures = [result for result in results if isinstance(result, Exception)]
    if failures:
        on_failure(episode_id, failures)
    else:
        mark(episode_id, "ready")


def on_failure(episode_id: str, failures: list[Exception]) -> None:
    log.error("episode %s failed: %s", episode_id, failures)
    mark(episode_id, "failed")
