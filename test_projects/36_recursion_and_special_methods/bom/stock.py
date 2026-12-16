from bom.parts import Part

LEVELS = {"rim": 4, "frame": 0}


def level(ref: str) -> int:
    return LEVELS.get(ref, 0)


def missing_parts(part: Part) -> list[dict]:
    from bom.purchasing import suggest

    return [suggest(leaf.ref) for leaf in part if level(leaf.ref) < 1]
