// The graph of a saved run, on Runs and Compare; zoom and drag, on the Map too.
import { $, ZOOM_BUTTONS, esc, titleOf } from "./html.js";
import { SMALLEST_ZOOM, card, dressCard, edgesHtml, layout } from "./live_graph.js";
import { savedRun } from "./run.js";
import { cardsById, looked, runsPage } from "./state.js";
import { runAt } from "./words.js";

export const NODE_WIDTH = 210,
  NODE_HEIGHT = 44;

export function execGraph(saved, pick = runsPage.pick, key = saved.run.id) {
  const run = savedRun(saved),
    { pos, links, box } = layout(run),
    open = pick?.run === saved.run.id,
    at = open ? run.steps[pick.steps[0]]?.node : null;
  const of = new Map();
  for (const step of run.steps) if (step) (of.get(step.node) || of.set(step.node, []).get(step.node)).push(step.id);
  const template = document.createElement("template");
  template.innerHTML = [...pos.keys()].map(card).join("");
  for (const el of template.content.children) {
    const id = el.dataset.id,
      position = pos.get(id),
      steps = of.get(id);
    dressCard(el, id, run);
    el.style.left = `${position.x - box.x}px`;
    el.style.top = `${position.y - box.y}px`;
    el.classList.toggle("sel", id === at);
    if (steps) el.dataset.steps = `${saved.run.id}:${steps.slice(0, 50).join()}`;
  }
  return `<div class="xrow"><div class="xg" data-xg="${key}" data-w="${box.w}" data-h="${box.h}"><div class="xw same" style="width:${box.w}px;height:${box.h}px"><svg class="edges" viewBox="${box.x} ${box.y} ${box.w} ${box.h}" width="${box.w}" height="${box.h}">${edgesHtml(pos, links, at)}</svg>${[...template.content.children].map((el) => el.outerHTML).join("")}</div>${ZOOM_BUTTONS}</div>${open ? pickPanel(saved, pick) : ""}</div>`;
}

// the view of each graph: {x, y, k} once the user moved it, else the whole graph
export const cameras = {},
  fittedCamera = (graph) => {
    const width = +graph.dataset.w,
      height = +graph.dataset.h,
      zoom = Math.min(
        1,
        Math.max(SMALLEST_ZOOM, Math.min((graph.clientWidth - 48) / width, (graph.clientHeight - 76) / height)),
      );
    return {
      k: zoom,
      x: Math.max(24, (graph.clientWidth - width * zoom) / 2),
      y: Math.max(26, (graph.clientHeight - height * zoom) / 2),
    };
  };

export function placeGraph(graph) {
  const cam = cameras[graph.dataset.xg] || fittedCamera(graph),
    sel = cameras[graph.dataset.xg] && graph.querySelector(".card.sel");
  if (sel) {
    const at = (p, size, v, end) =>
      p * cam.k + v < 20 ? 20 - p * cam.k : (p + size) * cam.k + v > end - 24 ? end - 24 - (p + size) * cam.k : v;
    cam.x = at(sel.offsetLeft, sel.offsetWidth + 16, cam.x, graph.clientWidth);
    cam.y = at(sel.offsetTop, sel.offsetHeight, cam.y, graph.clientHeight - 36);
  } // never hidden by the panel
  graph.firstChild.style.transform = `translate(${cam.x}px,${cam.y}px) scale(${cam.k})`;
}

function zoomGraph(graph, factor, px = graph.clientWidth / 2, py = graph.clientHeight / 2) {
  const id = graph.dataset.xg,
    cam = cameras[id] || fittedCamera(graph),
    zoom = Math.min(2.5, Math.max(SMALLEST_ZOOM, cam.k * factor));
  cameras[id] = { k: zoom, x: px - (px - cam.x) * (zoom / cam.k), y: py - (py - cam.y) * (zoom / cam.k) };
  showGraph(graph);
}

const showGraph = (graph) => {
  const cam = cameras[graph.dataset.xg] || fittedCamera(graph);
  graph.firstChild.style.transform = `translate(${cam.x}px,${cam.y}px) scale(${cam.k})`;
};

const glideOnce = (graph) => {
  graph.classList.add("glide");
  setTimeout(() => graph.classList.remove("glide"), 260);
};

export const zoomKey = (button, graph) => {
  glideOnce(graph);
  if (button.dataset.xz === "fit") {
    delete cameras[graph.dataset.xg];
    return showGraph(graph);
  }
  zoomGraph(graph, button.dataset.xz === "in" ? 1.2 : 1 / 1.2);
};

export let graphDrag = null,
  graphMoved = false; // a graph being dragged

document.addEventListener("pointerdown", (e) => {
  graphMoved = false;
  const graph = e.target.closest(".xg");
  if (!graph || e.button || e.target.closest(".card[data-steps], .card[data-mid], .xctl")) return;
  const cam = cameras[graph.dataset.xg] || fittedCamera(graph);
  graphDrag = {
    id: graph.dataset.xg,
    x: e.clientX - cam.x,
    y: e.clientY - cam.y,
    k: cam.k,
    from: [e.clientX, e.clientY],
  };
  e.preventDefault();
});

addEventListener("pointermove", (e) => {
  if (!graphDrag || (!graphMoved && Math.hypot(e.clientX - graphDrag.from[0], e.clientY - graphDrag.from[1]) < 4))
    return;
  graphMoved = true;
  cameras[graphDrag.id] = { x: e.clientX - graphDrag.x, y: e.clientY - graphDrag.y, k: graphDrag.k };
  const x = $(`.xg[data-xg="${graphDrag.id}"]`);
  if (x) {
    x.classList.add("dragging");
    showGraph(x);
  }
});

for (const t of ["pointerup", "pointercancel"])
  addEventListener(t, () => {
    if (graphDrag) $(`.xg[data-xg="${graphDrag.id}"]`)?.classList.remove("dragging");
    graphDrag = null;
  });

document.addEventListener(
  "wheel",
  (e) => {
    // a pinch, or ctrl / cmd with the wheel: among the runs, the wheel alone scrolls the page
    const graph = e.target.closest?.(".xg");
    if (!graph || !(e.ctrlKey || e.metaKey || graph.closest("#mapv, #cmpv"))) return;
    e.preventDefault();
    const box = graph.getBoundingClientRect();
    zoomGraph(graph, Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX - box.left, e.clientY - box.top);
  },
  { passive: false },
);

addEventListener("resize", () => document.querySelectorAll(".xg").forEach(showGraph));

function pickPanel(saved, pick = runsPage.pick) {
  // next to the graph, in the same area: the same panel as in API, for this saved run
  const run = savedRun(saved),
    step = run.steps[pick.steps[pick.nth]];
  if (!step) return "";
  Object.assign(looked, { run, node: step.node, rid: saved.run.id });
  const card = cardsById[step.node];
  return `<aside class="xside" data-xside data-k="${pick.run}:${pick.steps[pick.nth]}"><header><i style="--c:${step.error ? "#f87171" : "#60a5fa"}"></i><div><h5>${esc(titleOf(card))}</h5><small>${esc(runAt(run, card))}</small></div><button class="btn icon" data-xclose title="Close"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></header><div class="runfn"></div></aside>`;
}
