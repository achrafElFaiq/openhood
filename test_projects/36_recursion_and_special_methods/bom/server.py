from fastapi import Depends, FastAPI, HTTPException

from bom.catalogue import Catalogue, get_catalogue
from bom.pricing import Discount, Quote
from bom.render import render_part
from bom.session import ErpSession
from bom.stock import missing_parts

app = FastAPI(title="Bill of materials")


@app.get("/parts/{ref}")
def part_detail(ref: str, catalogue: Catalogue = Depends(get_catalogue)):
    if ref not in catalogue:
        raise HTTPException(404)
    part = catalogue[ref]
    return {"label": f"{part}", "depth": part.depth, "leaves": [leaf.ref for leaf in part]}


@app.get("/parts/{ref}/tree")
def part_tree(ref: str, catalogue: Catalogue = Depends(get_catalogue)):
    return {"text": render_part(catalogue[ref])}


@app.get("/parts/{ref}/price")
def part_price(ref: str, quantity: int = 1, catalogue: Catalogue = Depends(get_catalogue)):
    discount = Discount(threshold=100, rate=0.1)
    quote = Quote(catalogue[ref].cost * quantity) + Quote(12.5)
    return {"total": discount(quote).amount}


@app.get("/parts/{ref}/missing")
def part_missing(ref: str, catalogue: Catalogue = Depends(get_catalogue)):
    return missing_parts(catalogue[ref])


@app.get("/cheapest")
def cheapest(catalogue: Catalogue = Depends(get_catalogue)):
    return {"ref": min(catalogue.roots).ref, "roots": len(catalogue)}


@app.post("/erp/sync")
def sync(catalogue: Catalogue = Depends(get_catalogue)):
    return ErpSession().push(catalogue.refs())
