from .memory import MemoryStore
from .s3 import S3Store

STORES = {"memory": MemoryStore, "s3": S3Store}


def open_store(kind: str, bucket: str):
    return STORES[kind](bucket)
