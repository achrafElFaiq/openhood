import os

MODELS = os.environ.get("ASSISTANT_MODELS", "small").split(",")
FEATURES = {"voice": True, "images": False}
