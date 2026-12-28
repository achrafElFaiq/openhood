class ParcelRepository:
    def __init__(self, pool):
        self._pool = pool

    async def get(self, reference: str) -> dict | None:
        row = await self._pool.fetchrow("SELECT * FROM parcels WHERE reference = $1", reference)
        return self._to_dict(row) if row else None

    async def move(self, reference: str, depot: str) -> None:
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("UPDATE parcels SET depot = $2 WHERE reference = $1", reference, depot)
                await conn.execute("INSERT INTO moves (reference, depot) VALUES ($1, $2)", reference, depot)

    async def export(self, depot: str):
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                async for row in conn.cursor("SELECT * FROM parcels WHERE depot = $1", depot):
                    yield self._to_dict(row)

    def _to_dict(self, row) -> dict:
        return {"reference": row.get("reference"), "depot": row.get("depot")}
