from uuid import uuid4


class ThreadStore:
    _threads: dict[str, list[dict]] = {}

    @classmethod
    def create(cls) -> str:
        thread_id = uuid4().hex
        cls._threads[thread_id] = []
        return thread_id

    @classmethod
    def get(cls, thread_id: str) -> list[dict]:
        return cls._threads.get(thread_id, [])

    @classmethod
    def append(cls, thread_id: str, role: str, content: str) -> list[dict] | None:
        if thread_id not in cls._threads:
            return None
        cls._threads[thread_id].append({"role": role, "content": content})
        return cls._threads[thread_id]

    @classmethod
    def delete(cls, thread_id: str) -> None:
        cls._threads.pop(thread_id, None)
