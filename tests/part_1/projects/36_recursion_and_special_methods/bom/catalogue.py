from functools import cached_property, lru_cache

from bom.parts import Part

BIKE = {
    "ref": "bike",
    "children": [
        {"ref": "wheel", "children": [{"ref": "rim", "price": 30}, {"ref": "spoke", "price": 0.4}]},
        {"ref": "frame", "price": 220},
    ],
}
PUMP = {"ref": "pump", "price": 18}


def build(data: dict) -> Part:
    return Part(data["ref"], data.get("price", 0), [build(child) for child in data.get("children", [])])


class Catalogue:
    def __init__(self, *trees: dict):
        self.roots = [build(tree) for tree in trees]

    @cached_property
    def by_ref(self) -> dict[str, Part]:
        found: dict[str, Part] = {}
        for root in self.roots:
            self._collect(root, found)
        return found

    def _collect(self, part: Part, found: dict[str, Part]) -> None:
        found[part.ref] = part
        for child in part.children:
            self._collect(child, found)

    def __getitem__(self, ref: str) -> Part:
        return self.by_ref[ref]

    def __contains__(self, ref: str) -> bool:
        return ref in self.by_ref

    def __len__(self) -> int:
        return len(self.roots)

    def refs(self) -> list[str]:
        return list(self.by_ref)


@lru_cache(maxsize=1)
def get_catalogue() -> Catalogue:
    return Catalogue(BIKE, PUMP)
