from flask import Blueprint, abort, jsonify, request

from .stock import Stock, supplier_price

bp = Blueprint("products", __name__)
stock = Stock()


@bp.get("/<sku>")
def show_product(sku):
    product = stock.get(sku)
    if product is None:
        abort(404)
    return jsonify(product | {"price": supplier_price(sku)})


@bp.route("/<sku>", methods=["PUT", "PATCH"])
def update_product(sku):
    stock.put(sku, request.get_json())
    return "", 204
