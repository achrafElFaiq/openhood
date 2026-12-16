import asyncio
import subprocess
from pathlib import Path


def duration(path: str) -> float:
    size = Path(path).stat().st_size
    return size / 16_000


def _command(path: str, rate: int) -> list[str]:
    return ["ffmpeg", "-i", path, "-ar", str(rate), f"{path}.{rate}.mp3"]


def encode(path: str, rate: int) -> str:
    command = _command(path, rate)
    subprocess.run(command, check=True)
    return command[-1]


async def encode_all(path: str) -> list[str]:
    return await asyncio.gather(*(asyncio.to_thread(encode, path, rate) for rate in (22050, 44100)))
