import asyncio
import os
import signal

import uvicorn

from radio.internal import internal
from radio.public import public


async def main():
    servers = [
        uvicorn.Server(uvicorn.Config(public, port=int(os.environ["PORT"]))),
        uvicorn.Server(uvicorn.Config(internal, port=int(os.environ["SECOND_PORT"]))),
    ]

    async def serve(server):
        await server.serve()
        for other in servers:
            other.should_exit = True

    await asyncio.gather(*(serve(server) for server in servers))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
