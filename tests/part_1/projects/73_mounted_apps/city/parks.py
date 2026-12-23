from fastapi import Depends, FastAPI, Header

from city.trees import trees

parks = FastAPI(title="Parks", version="8", docs_url="/try", openapi_tags=[{"name": "parks", "description": "Green."}])
parks.mount("/trees", trees)


def key(x_key: str = Header()):
    return x_key


@parks.get("/{park}", tags=["parks"], summary="One park", dependencies=[Depends(key)])
def park(park: str, detail: bool = False):
    return park
