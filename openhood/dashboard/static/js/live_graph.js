// API page: the graph of the run, drawn while it runs.
import { $, colorOf, esc, isFunction, still } from "./html.js";
import { renderOverview } from "./overview.js";
import { select } from "./routes.js";
import { closeSide } from "./side_panel.js";
import { cardsById, state } from "./state.js";

const canvas = $("#canvas"),
  world = $("#world"),
  svg = $("#edges");

export const SMALLEST_ZOOM = 0.01; // low enough for the whole of the largest graph

let view = { x: 0, y: 0, k: 1 };

const apply = () => (world.style.transform = `translate(${view.x}px,${view.y}px) scale(${view.k})`);

let drag = null,
  dragged = false;

canvas.addEventListener("mousedown", (e) => {
  if (e.target.closest(".card")) return;
  settle();
  dragged = false;
  drag = { x: e.clientX - view.x, y: e.clientY - view.y };
  canvas.classList.add("dragging");
});

addEventListener("mousemove", (e) => {
  if (!drag) return;
  if (Math.hypot(e.movementX, e.movementY) > 1) {
    dragged = true;
    hold();
  }
  view.x = e.clientX - drag.x;
  view.y = e.clientY - drag.y;
  apply();
});

addEventListener("mouseup", () => {
  drag = null;
  canvas.classList.remove("dragging");
});

canvas.addEventListener("click", (e) => {
  if (dragged || !state.linksLit || e.target.closest(".card, #rightctl")) return;
  state.linksLit = false;
  state.card = "api";
  closeSide();
  renderFlow(false);
});

canvas.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
    hold();
    const box = canvas.getBoundingClientRect(),
      mx = e.clientX - box.left,
      my = e.clientY - box.top;
    const zoom = Math.min(2.5, Math.max(SMALLEST_ZOOM, view.k * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015))));
    view.x = mx - (mx - view.x) * (zoom / view.k);
    view.y = my - (my - view.y) * (zoom / view.k);
    view.k = zoom;
    apply();
  },
  { passive: false },
);

const zoomBy = (factor) => {
  hold();
  const cx = canvas.clientWidth / 2,
    cy = canvas.clientHeight / 2,
    zoom = Math.min(2.5, Math.max(SMALLEST_ZOOM, view.k * factor));
  view.x = cx - (cx - view.x) * (zoom / view.k);
  view.y = cy - (cy - view.y) * (zoom / view.k);
  view.k = zoom;
  apply();
};

$("#zin").onclick = () => zoomBy(1.2);

$("#zout").onclick = () => zoomBy(1 / 1.2);

$("#zfit").onclick = () => moveTo(camera());

addEventListener("resize", () => {
  if (state.drawn) {
    settle();
    state.drawn.width = canvas.clientWidth;
    view = camera();
    apply();
  }
});

const cardElements = new Map(); // card elements by node

function camera() {
  // the whole graph, centred in the space left by the panel
  const left = 28,
    right = canvas.clientWidth - 28,
    top = 28,
    bottom = canvas.clientHeight - 64,
    box = state.drawn.box;
  const zoom = Math.min(1.1, Math.max(SMALLEST_ZOOM, Math.min((right - left) / box.w, (bottom - top) / box.h)));
  return {
    k: zoom,
    x: (left + right) / 2 - (box.x + box.w / 2) * zoom,
    y: (top + bottom) / 2 - (box.y + box.h / 2) * zoom,
  };
}

function keepInView() {
  // nothing opened or closed: the view stays as the user left it, shifted only when the selected node is out of sight
  const c = state.linksLit && state.drawn.pos.get(state.card),
    { k } = view;
  if (!c) return { ...view };
  const at = (p, size, v, from, to) =>
    p * k + v < from ? from - p * k : (p + size) * k + v > to ? to - (p + size) * k : v;
  return {
    k,
    x: at(c.x, CARD_WIDTH, view.x, 20, canvas.clientWidth - 20),
    y: at(c.y, CARD_HEIGHT, view.y, 24, canvas.clientHeight - 64),
  };
}

export function dressCard(el, id, run) {
  // what a run adds to a card: its state, its time, its number, a call to the outside
  const look = run?.nodes.get(id);
  for (const c of ["ran", "now", "bad"]) el.classList.toggle(c, look?.state === c);
  look?.text ? (el.dataset.t = look.text) : delete el.dataset.t;
  const put = (cls, text) => {
    let b = el.querySelector(`.${cls}`);
    if (!text) return b?.remove();
    if (!b) {
      b = document.createElement("span");
      b.className = cls;
      el.append(b);
    }
    if (b.textContent !== text) b.textContent = text;
  };
  put("num", look?.no || "");
  put("ext", run?.ext.has(id) ? "External" : "");
}

const lightCards = () => {
  for (const [id, el] of cardElements) {
    el.classList.toggle("sel", id === state.card);
    dressCard(el, id, state.run);
  }
};

export const pulse = (el = cardElements.get(state.card)) => {
  if (!el || still.matches || el.getAnimations().some((a) => a.id === "pulse")) return;
  el.animate([{ transform: "scale(1)" }, { transform: "scale(1.05)" }, { transform: "scale(1)" }], {
    id: "pulse",
    duration: 260,
    easing: "ease-out",
  });
};

let motion = null; // the running move of the camera: {raf}

const settle = () => {
  if (motion) {
    cancelAnimationFrame(motion.raf);
    motion = null;
  }
};

const hold = () => {
  settle();
  if (state.run && !state.run.done) state.run.held = true;
}; // the user moved the view while it is drawn: it is theirs

function drawAt(pos) {
  for (const [id, p] of pos) {
    const st = cardElements.get(id).style;
    st.left = p.x + "px";
    st.top = p.y + "px";
  }
  svg.innerHTML = edgesHtml(pos);
}

function moveTo(to) {
  // zoom and centre move together, so the view glides
  if (motion) {
    cancelAnimationFrame(motion.raf);
    motion = null;
  }
  if (still.matches || document.hidden) {
    view = to;
    apply();
    return;
  }
  const from = { ...view },
    halfWidth = canvas.clientWidth / 2,
    halfHeight = canvas.clientHeight / 2,
    started = performance.now(),
    duration = 480;
  const mid = (v) => [(halfWidth - v.x) / v.k, (halfHeight - v.y) / v.k],
    [ax, ay] = mid(from),
    [bx, by] = mid(to);
  const step = (now) => {
    const part = Math.min(1, Math.max(0, (now - started) / duration)),
      eased = part < 0.5 ? 4 * part ** 3 : 1 - (2 - 2 * part) ** 3 / 2,
      zoom = from.k * (to.k / from.k) ** eased;
    view = { k: zoom, x: halfWidth - (ax + (bx - ax) * eased) * zoom, y: halfHeight - (ay + (by - ay) * eased) * zoom };
    apply();
    if (part < 1) motion.raf = requestAnimationFrame(step);
    else {
      motion = null;
      view = to;
      apply();
    }
  };
  motion = { raf: requestAnimationFrame(step) };
}

const CARD_WIDTH = 230,
  CARD_HEIGHT = 44,
  COLUMN_GAP = 90,
  ROW_GAP = 18;

const breakable = (t) => esc(t).replace(/([._])/g, "$1<wbr>"); // long names break at . and _ instead of being cut

export function card(id) {
  // a pill: the function's name(), a file's name, a class name
  const node = cardsById[id];
  if (node.kind === "library")
    return (
      `<div class="card libbox" data-id="${esc(id)}" style="--c:#71717a;width:${CARD_WIDTH}px;height:${CARD_HEIGHT}px">` +
      `<svg viewBox="0 0 24 24"><path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/></svg><span class="lt"><em>${node.name === node.package ? "" : `${esc(node.package)} · `}library</em><b>${esc(node.name)}</b></span></div>`
    );
  const text = isFunction(node) ? `${node.name}()` : node.name;
  return `<div class="card pill${node.entry ? " file" : ""}" data-id="${esc(id)}" style="--c:${node.entry ? "#f472b6" : colorOf(node)};width:${CARD_WIDTH}px;height:${CARD_HEIGHT}px"><span class="nm">${breakable(text)}</span></div>`;
}

export function edgesHtml(
  pos,
  links = state.drawn.links,
  at = state.linksLit && pos.has(state.card) ? state.card : null,
) {
  const mid = CARD_HEIGHT / 2;
  return links
    .map((link) => {
      const from = pos.get(link.a),
        to = pos.get(link.b),
        hot = at && (link.a === at || link.b === at);
      let path,
        tip = `M${to.x},${to.y + mid} l-7,-4 l0,8 z`;
      if (link.a === link.b) {
        path = `M${from.x + CARD_WIDTH - 46},${from.y} c0,-28 -50,-28 -50,-5`;
        tip = `M${from.x + CARD_WIDTH - 96},${from.y} l-4,-7 l8,0 z`;
      } // it called itself
      else if (to.x > from.x) {
        const bend = Math.max(36, (to.x - from.x - CARD_WIDTH) / 2);
        path = `M${from.x + CARD_WIDTH},${from.y + mid} C${from.x + CARD_WIDTH + bend},${from.y + mid} ${to.x - bend},${to.y + mid} ${to.x},${to.y + mid}`;
      } else {
        const x0 = from.x === to.x ? from.x + CARD_WIDTH : from.x,
          bend = from.x === to.x ? 64 : -44;
        path = `M${x0},${from.y + mid} C${x0 + bend},${from.y + mid} ${to.x + CARD_WIDTH + 64},${to.y + mid} ${to.x + CARD_WIDTH + 6},${to.y + mid}`;
        tip = `M${to.x + CARD_WIDTH},${to.y + mid} l7,-4 l0,8 z`;
      } // back to a card on the left, or in the same column
      return `<g class="lk ran${hot ? " hot" : ""}"${hot ? ` style="--c:${cardsById[at].entry ? "#f472b6" : colorOf(cardsById[at])}"` : ""}><path class="ln" d="${path}"/><path class="head" d="${tip}"/></g>`;
    })
    .join("");
}

// Left to right: who called whom. Top to bottom: the order they started. A card gets its place when it appears, next to the one that
// called it first and under what is already in its column, and never moves after that.
export function layout(run = state.run) {
  const links = [...run.links.values()],
    pos = run.pos;
  for (const id of run.nodes.keys())
    if (!pos.has(id)) {
      const caller = pos.get(run.first.get(id)),
        column = caller ? caller.d + 1 : 0,
        y = Math.max(run.free[column] ?? 0, caller ? caller.y : 0);
      pos.set(id, { x: column * (CARD_WIDTH + COLUMN_GAP), y, d: column });
      run.free[column] = y + CARD_HEIGHT + ROW_GAP;
    }
  const places = [...pos.values()],
    y = Math.min(...places.map((one) => one.y)) - 24;
  return {
    run,
    pos,
    links,
    box: {
      x: -20,
      y,
      w: Math.max(...places.map((one) => one.x)) + CARD_WIDTH + 40,
      h: Math.max(...places.map((one) => one.y)) + CARD_HEIGHT + 24 - y,
    },
  };
}

function follow() {
  // while it is drawn: the camera stays still, and steps back only when a card would be out of sight
  const box = state.drawn.box,
    width = canvas.clientWidth - 30,
    height = canvas.clientHeight - 70,
    before = state.run.cam;
  if (before && (box.x + box.w) * before.k + before.x <= width && (box.y + box.h) * before.k + before.y <= height)
    return null;
  const room = before ? 1.15 : 1,
    zoom = Math.max(
      SMALLEST_ZOOM,
      Math.min(before ? before.k : 0.9, (width - 30) / (box.w * room), (height - 40) / (box.h * room)),
    );
  return (state.run.cam = { k: zoom, x: 30 - box.x * zoom, y: 40 - box.y * zoom });
}

export function renderFlow(move = true) {
  $("#fnote").textContent = "";
  document.body.classList.toggle("ov", !state.card);
  document
    .querySelectorAll("#topbar [data-view]")
    .forEach((b) => b.classList.toggle("on", b.dataset.view === (state.card ? "api" : "overview")));
  if (!state.card || !state.run) {
    settle();
    state.drawn = null;
    world.querySelectorAll(".card").forEach((c) => c.remove());
    cardElements.clear();
    svg.innerHTML = "";
    if (!state.card) renderOverview();
    return;
  }
  const before = state.drawn?.run === state.run;
  const wide = state.drawn?.width;
  state.drawn = layout();
  state.drawn.width = canvas.clientWidth;
  for (const [id, el] of cardElements)
    if (!state.drawn.pos.has(id)) {
      cardElements.delete(id);
      if (before) {
        el.classList.add("out");
        setTimeout(() => el.remove(), 180);
      } else el.remove();
    }
  for (const id of state.drawn.pos.keys()) {
    // a card is replaced only when what it shows has changed
    const html = card(id),
      el = cardElements.get(id);
    if (el?.html === html) continue;
    const template = document.createElement("template");
    template.innerHTML = html;
    const c = template.content.firstElementChild;
    c.html = html;
    if (el) el.replaceWith(c);
    else {
      c.classList.add("in");
      world.append(c);
    }
    cardElements.set(id, c);
  }
  lightCards();
  drawAt(state.drawn.pos);
  if (!before) {
    if (motion) {
      cancelAnimationFrame(motion.raf);
      motion = null;
    }
    view = state.run.done || state.run.nodes.size > 1 ? camera() : follow();
    state.run.cam ||= view;
    apply();
  } else if (!state.run.done) {
    const to = !state.run.held && follow();
    if (to) moveTo(to);
  } else if (!state.run.fit || wide !== state.drawn.width) {
    if (state.run.fit || !state.run.held) moveTo(camera());
    state.run.fit = true;
  } // drawn: the whole graph
  else if (move) moveTo(keepInView());
}

world.addEventListener("mouseover", (e) => {
  const c = e.target.closest(".card[data-id]");
  if (c && !drag && !c.contains(e.relatedTarget)) pulse(c);
});

world.addEventListener("click", (e) => {
  const c = e.target.closest(".card[data-id]");
  if (!c || !cardsById[c.dataset.id]) return;
  if (!cardsById[c.dataset.id].entry) document.body.classList.add("side-open"); // opened first, so the camera knows the space left
  state.linksLit = true;
  select(c.dataset.id);
  pulse();
});
