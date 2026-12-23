from fastapi import FastAPI

from .routers import appointments, patients

app = FastAPI(title="Clinic API")

app.include_router(patients.router)
app.include_router(appointments.router, prefix="/appointments", tags=["appointments"])


@app.get("/health")
async def health():
    return {"status": "ok"}
