from fastapi import FastAPI
from openhood import openhood

from assistant import api, config
from assistant.agents.research import Code, Research


def create_app():
    app = FastAPI(title="Assistant", openapi_tags=[{"name": "agents"}, {"name": "chat", "description": "Talk."}])
    for router in (api.chat, api.threads):
        app.include_router(router, prefix="/v1")
    for agent in (Research(), Code()):
        app.include_router(agent.router(), prefix="/v1/agents")
    for feature, path, function in (("voice", "/voice", api.transcribe), ("images", "/images", api.draw)):
        if config.FEATURES[feature]:
            app.add_api_route("/v1" + path, function, methods=["POST"], tags=[feature])
    app.post("/v1/files", tags=["files"], openapi_extra={"x-max-size": "10MB"})(api.index_files)
    for model in config.MODELS:

        @app.get(f"/v1/models/{model}", tags=["models"], operation_id=f"model_{model}")
        def model_card(name: str = model):
            return name

    return app


app = create_app()
openhood(app)
