from bom.parts import Part


def render_part(part: Part, level: int = 0) -> str:
    line = "  " * level + part.ref
    if part.is_leaf:
        return line
    return line + "\n" + render_children(part, level + 1)


def render_children(part: Part, level: int) -> str:
    return "\n".join(render_part(child, level) for child in part.children)
