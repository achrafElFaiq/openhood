from fastapi import FastAPI

from .routers import appointments, patients


def create_app() -> FastAPI:
    app = FastAPI(title="Clinic")
    app.include_router(patients.router)
    app.include_router(appointments.router)
    return app


app = create_app()
