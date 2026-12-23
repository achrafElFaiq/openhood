from contextlib import asynccontextmanager

import asyncpg

from depot.settings import DSN


@asynccontextmanager
async def lifespan(app):
    async with asyncpg.create_pool(DSN, min_size=2, max_size=10) as pool:
        app.state.pool = pool
        yield
