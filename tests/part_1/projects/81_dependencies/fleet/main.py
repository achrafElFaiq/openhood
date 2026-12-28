from fastapi import Depends, FastAPI, Header
from openhood import openhood

from fleet import deps, trucks


def version(x_api_version: int = Header(1)):
    return x_api_version


app = FastAPI(title="Fleet", dependencies=[Depends(version)])
app.include_router(trucks.router)


@app.get("/ping")
def ping():
    return "pong"


async def fake_tenant():
    return "test"


app.dependency_overrides[deps.tenant] = fake_tenant
openhood(app)
