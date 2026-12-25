"""Colours and places of what is on the page, as the browser drew them."""
import colorsys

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


def is_dark(page):
    return sum(page.locator("body").evaluate(COLOUR, "backgroundColor")) < 3 * 128


def boxes(elements):
    """Where each element is, read in one step: the page can draw them again between two steps."""
    return elements.evaluate_all(
        "elements => elements.map(element => element.getBoundingClientRect())"
        ".map(({x, y, width, height}) => ({x, y, width, height}))"
    )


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
            }
        }
        cut ||= right > innerWidth + 1 && document.documentElement.scrollWidth <= innerWidth;
        const titled = parent.closest("[title]");
        const explained = titled !== null && titled.title.includes(text);
        const lineHeight = Math.min(...[...range.getClientRects()].map(line => line.height));
        found.push({text, left, right, top, bottom, lineHeight, cut, explained});
    }
    return found;
}"""


def visible_texts(page):
    return page.evaluate(VISIBLE_TEXTS)


def texts_over_another(page):
    """Pairs of texts that cover each other. A quarter of a line is free: fonts have empty margins."""
    texts = [text for text in visible_texts(page) if text["right"] - text["left"] > 3 and text["bottom"] - text["top"] > 3]
    return [(a["text"][:60], b["text"][:60]) for i, a in enumerate(texts) for b in texts[i + 1:] if cover(a, b)]


def cover(a, b):
    across = min(a["right"], b["right"]) - max(a["left"], b["left"])
    down = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
    return across > 3 and down > min(a["lineHeight"], b["lineHeight"]) / 4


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
