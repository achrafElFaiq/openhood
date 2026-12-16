from flask import Flask

from .products import bp as products_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.register_blueprint(products_bp, url_prefix="/products")

    @app.route("/")
    def home():
        return {"shop": "open"}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app
