import os

ENABLE_TRACKING = os.getenv("ENABLE_TRACKING", "true").lower() == "true"
ENABLE_LOYALTY = os.getenv("ENABLE_LOYALTY", "false").lower() == "true"
DEBUG = False
