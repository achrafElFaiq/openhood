from __future__ import annotations

from collections.abc import Iterator


class Part:
    def __init__(self, ref: str, price: float = 0, children: list[Part] | None = None):
        self.ref = ref
        self.price = price
        self.children = children or []

    def __str__(self) -> str:
        return f"{self.ref} ({len(self.children)} parts)"

    def __iter__(self) -> Iterator[Part]:
        if not self.children:
            yield self
        for child in self.children:
            yield from child

    def __lt__(self, other: Part) -> bool:
        return self.cost < other.cost

    @property
    def cost(self) -> float:
        return self.price + sum(child.cost for child in self.children)

    @property
    def depth(self) -> int:
        return 1 + max((child.depth for child in self.children), default=0)

    @property
    def is_leaf(self) -> bool:
        return not self.children
