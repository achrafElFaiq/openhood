"""Colours and places of what is on the page, as the browser drew them."""
import colorsys

from waiting import wait_until

COLOUR = """(element, property) => {
    const canvas = document.createElement("canvas").getContext("2d", {willReadFrequently: true});
    canvas.fillStyle = getComputedStyle(element)[property];
    canvas.fillRect(0, 0, 1, 1);
    return [...canvas.getImageData(0, 0, 1, 1).data].slice(0, 3);
}"""

HUES = {"red": (-15, 14), "orange": (14, 33), "amber": (33, 58), "green": (90, 175), "blue": (195, 245), "violet": (245, 300)}


def colour(element, property="color"):
    """The name of the colour of an element."""
    red, green, blue = (part / 255 for part in element.evaluate(COLOUR, property))
    degrees = colorsys.rgb_to_hls(red, green, blue)[0] * 360
    degrees = degrees - 360 if degrees > 345 else degrees
    return next((name for name, (low, high) in HUES.items() if low <= degrees < high), f"{degrees:.0f} degrees")


def is_grey(element, property="color"):
    parts = element.evaluate(COLOUR, property)
    return max(parts) - min(parts) < 25


def is_dark(page):
    return sum(page.locator("body").evaluate(COLOUR, "backgroundColor")) < 3 * 128


def read_all(elements, what):
    """Reads something of each element. Again when the page replaced them by new ones between finding and reading them."""
    read = f"elements => elements.every(element => element.isConnected) ? elements.map({what}) : null"
    return wait_until(elements.page, lambda: elements.evaluate_all(read), lambda values: values is not None, "a page to read")


def texts(elements):
    return read_all(elements, "element => element.innerText")


def boxes(elements):
    """Where each element is."""
    return read_all(elements, "e => (({x, y, width, height}) => ({x, y, width, height}))(e.getBoundingClientRect())")


def box(element):
    return boxes(element)[0]


def centers(elements):
    return [(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2) for box in boxes(elements)]


def from_left_to_right(elements):
    places = boxes(elements)
    return [elements.nth(number) for number in sorted(range(len(places)), key=lambda number: places[number]["x"])]


# Every piece of text that can be seen: its text, its box, and how much of it is hidden by a
# parent that cuts it without a scroll bar.
VISIBLE_TEXTS = """() => {
    const found = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
        const text = walker.currentNode.textContent.trim();
        const parent = walker.currentNode.parentElement;
        if (!text || ["SCRIPT", "STYLE"].includes(parent.tagName)) continue;
        if (!parent.checkVisibility({visibilityProperty: true, opacityProperty: true})) continue;
        const range = document.createRange();
        range.selectNodeContents(walker.currentNode);
        const box = range.getBoundingClientRect();
        let {left, right, top, bottom} = box;
        let cut = false;
        for (let e = parent; e && e !== document.documentElement; e = e.parentElement) {
            const style = getComputedStyle(e), edge = e.getBoundingClientRect();
            if (style.overflowX !== "visible") {
                if (style.overflowX === "hidden" || style.overflowX === "clip")
                    cut ||= right > edge.right + 1 || left < edge.left - 1;
                left = Math.max(left, edge.left); right = Math.min(right, edge.right);
            }
            if (style.overflowY !== "visible") {
                top = Math.max(top, edge.top); bottom = Math.min(bottom, edge.bottom);
                // What was scrolled goes under a header that stays at the top.
                const header = [...e.children].find(child => getComputedStyle(child).position === "sticky");
                if (header && !header.contains(parent)) top = Math.max(top, header.getBoundingClientRect().bottom);
            }
        }
        cut ||= right > innerWidth + 1 && document.documentElement.scrollWidth <= innerWidth;
        const titled = parent.closest("[title]");
        const explained = titled !== null && titled.title.includes(text);
        // The part that is seen of each line of this text.
        const lines = [...range.getClientRects()].map(line => ({
            left: Math.max(line.left, left), right: Math.min(line.right, right),
            top: Math.max(line.top, top), bottom: Math.min(line.bottom, bottom), height: line.height,
        })).filter(line => line.right - line.left > 3 && line.bottom - line.top > 3);
        found.push({text, left, right, top, bottom, lines, cut, explained});
    }
    return found;
}"""


def visible_texts(page):
    return page.evaluate(VISIBLE_TEXTS)


def texts_over_another(page):
    """Pairs of texts that cover each other. A quarter of a line is free: fonts have empty margins."""
    texts = [text for text in visible_texts(page) if text["lines"]]
    return [(a["text"][:60], b["text"][:60]) for i, a in enumerate(texts) for b in texts[i + 1:] if cover(a, b)]


def cover(a, b):
    """Two texts can share a line: what counts is the box of each of their lines."""
    return min(shared(a, b)) > 0 and any(
        shared(one, other)[0] > 3 and shared(one, other)[1] > min(one["height"], other["height"]) / 4
        for one in a["lines"]
        for other in b["lines"]
    )


def shared(a, b):
    """How wide and how high the part is that two boxes share."""
    across = min(a["right"], b["right"]) - max(a["left"], b["left"])
    return across, min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])


def cut_texts(page):
    """The texts cut on their side, that no tooltip gives in full, even with the pointer on them."""
    missing = []
    height = page.viewport_size["height"]
    for text in visible_texts(page):
        if text["top"] > height or text["bottom"] < 0:
            continue  # it needs a scroll before the pointer can be on it
        if text["cut"] and not text["explained"] and text["right"] > text["left"] and text["bottom"] > text["top"]:
            before = times_in_full(page, text["text"])
            page.mouse.move((text["left"] + text["right"]) / 2, (text["top"] + text["bottom"]) / 2)
            if times_in_full(page, text["text"]) <= before:
                missing.append(text["text"][:80])
    return sorted(set(missing))


def times_in_full(page, text):
    """How many times the whole text can be read on the page, or in a tooltip."""
    return sum(text in found["text"] and (found["explained"] or not found["cut"]) for found in visible_texts(page))
