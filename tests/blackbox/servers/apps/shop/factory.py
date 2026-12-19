import os
from fastapi import FastAPI
import helpers

def create_app():
    app = FastAPI()
    @app.get("/item/{n}")
    def item(n: int):
        helpers.truth("item", n)
        return {"n": n, "price": helpers.price(n)}
    @app.get("/loop")
    def loop(): return {}
    if os.environ.get("USE_OPENHOOD", "1") == "1":
        from openhood import openhood
        openhood(app, port=int(os.environ["DASH"]))
    return app
