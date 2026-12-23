from collections import defaultdict
from collections.abc import Callable


class Producer:
    def __init__(self) -> None:
        self.handlers: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, topic: str):
        def register(handler: Callable) -> Callable:
            self.handlers[topic].append(handler)
            return handler

        return register

    def send(self, topic: str, payload: dict) -> None:
        for handler in self.handlers[topic]:
            handler(payload)


producer = Producer()
