from fastapi.openapi.utils import get_openapi


def operation_id(route):
    return f"{route.tags[0] if route.tags else 'main'}-{route.name}"


def with_logo(app):
    def openapi():
        if not app.openapi_schema:
            document = get_openapi(title="Deliveries for partners", version="9", routes=app.routes, webhooks=app.webhooks.routes, servers=app.servers)
            document["info"]["x-logo"] = {"url": "https://deliveries.example/logo.png"}
            document["paths"]["/legacy/{anything}"] = {"get": {"responses": {"200": {"description": "Served elsewhere"}}}}
            app.openapi_schema = document
        return app.openapi_schema

    return openapi
