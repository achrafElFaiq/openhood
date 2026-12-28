from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_oauth2_redirect_html
from loginkit import login_router
from openhood import openhood

app = FastAPI(title="Forum", swagger_ui_oauth2_redirect_url=None)
app.include_router(login_router("forum"), prefix="/auth", tags=["auth"])
app.get("/oauth/done", include_in_schema=False)(get_swagger_ui_oauth2_redirect_html)


@app.get("/threads")
def threads():
    return []


openhood(app)
