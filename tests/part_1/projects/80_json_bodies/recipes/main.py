from datetime import date
from typing import Annotated, Any, Union

from fastapi import Body, FastAPI
from openhood import openhood
from pydantic import Field

from recipes.schemas import Bake, Boil, Edit, Ingredient, Note, Page, Quantity, Recipe, Shopping, Steps

app = FastAPI(title="Recipes")


@app.post("/recipes")
def create(recipe: Recipe) -> Recipe:
    return recipe


@app.put("/recipes/{recipe_id}")
def update(recipe_id: int, recipe: Recipe, author: Annotated[str, Body()], note: Note | None = None):
    return recipe_id


@app.post("/ingredients")
def add_ingredient(ingredient: Annotated[Ingredient, Body(embed=True)]):
    return ingredient


@app.post("/ingredients/import")
def import_ingredients(page: Page[Ingredient], dry_run: bool = False) -> Page[Quantity]:
    return Page(items=[], total=0)


@app.patch("/titles")
def rename(edit: Edit[str]):
    return edit


@app.post("/cook")
def cook(how: Annotated[Union[Bake, Boil], Field(discriminator="kind")]):
    return how


@app.post("/cook/any")
def cook_any(how: Bake | Boil | None = None):
    return how


@app.post("/notes")
def add_note(note: Note):
    return note


@app.post("/shopping")
def shop(shopping: Shopping):
    return shopping


@app.post("/steps")
def steps(steps: Steps):
    return steps


@app.post("/quantities")
def quantities(quantities: list[Quantity] = [Quantity(amount=1)]):
    return quantities


@app.post("/raw")
def raw(data: dict[str, Any]):
    return data


@app.post("/raw/any")
def raw_any(data: Any = Body(None)):
    return data


@app.post("/remind")
def remind(on: date = Body(embed=True), message: str = Body("Cook!")):
    return on


@app.patch("/recipes/{recipe_id}")
def merge(recipe_id: int, changes: dict = Body(media_type="application/merge-patch+json")):
    return changes


@app.delete("/recipes")
def delete_many(ids: set[int]):
    return ids


openhood(app)
