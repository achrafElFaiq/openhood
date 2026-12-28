from fastapi import FastAPI

trees = FastAPI()


@trees.get("/{tree_id}")
def tree(tree_id: int):
    return tree_id
