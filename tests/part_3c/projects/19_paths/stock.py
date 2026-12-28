def load(name):
    """Gives something of another kind for each name: a text, nothing, a number, a list, an object."""
    if name == "none":
        return None
    if name == "number":
        return 3
    if name == "list":
        return [1, 2]
    if name == "object":
        return {"color": "red", "size": 4, "word": None}
    return name.upper()
