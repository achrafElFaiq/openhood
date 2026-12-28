"""What OpenHood prints."""

import sys


def say(text: str, stream: str = "stderr") -> None:
    """Never an error: the app must run even when nobody reads what it prints."""
    try:
        print(f"[openhood] {text}", file=getattr(sys, stream), flush=True)
    except (OSError, ValueError):
        pass
