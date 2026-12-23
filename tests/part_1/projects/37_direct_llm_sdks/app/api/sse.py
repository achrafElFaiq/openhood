async def as_events(chunks):
    async for chunk in chunks:
        yield f"data: {chunk}\n\n"
    yield "data: [DONE]\n\n"
