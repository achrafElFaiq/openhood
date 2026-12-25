// API page: the panel of a function.
import { fillFunction, showFunction } from "./function_panel.js";
import { $, block, colorOf, linkRow, titleOf, where } from "./html.js";
import { pulse, renderFlow } from "./live_graph.js";
import { renderTree, select } from "./routes.js";
import { cardsById, pickedCalls, state } from "./state.js";
import { runAt } from "./words.js";

export const inPanelNow = () => ({ node: state.panel.node, call: pickedCalls[state.panel.node] ?? 0 });

function sideLibrary(library) {
  const name = (id) => cardsById[id];
  const links = [...(state.run?.links.values() || [])];
  return (
    block(
      "Called from",
      links.filter((link) => link.b === library.id).map((link) => linkRow(name(link.a))),
    ) +
    block(
      "Functions it ran",
      links.filter((link) => link.a === library.id).map((link) => linkRow(name(link.b))),
    )
  );
}

export const closeSide = () => {
  state.panel = null;
  $("#side").classList.remove("open");
  document.body.classList.remove("side-open");
};

export async function openSide(id, back = false) {
  const opened = cardsById[id];
  if (!opened || opened.entry) return;
  if (!back) state.trail = state.openedFrom ? [...state.trail, state.openedFrom] : [];
  state.openedFrom = null;
  const mine = (state.panel = { node: id });
  $("#s-back").hidden = !state.trail.length;
  $("#side .shead").style.setProperty("--c", colorOf(opened));
  $("#s-title").textContent = titleOf(opened);
  $("#s-sub").textContent = opened.kind === "library" ? `${opened.package} · library` : where(opened);
  $("#side").classList.add("open");
  document.body.classList.add("side-open");
  $("#s-body").innerHTML = "";
  $("#s-body").scrollTop = 0;
  if (opened.kind === "library") return void ($("#s-body").innerHTML = sideLibrary(opened));
  // a function: what it did in this run
  const sub = () => {
    $("#s-sub").textContent = runAt(state.run, opened);
  };
  sub();
  $("#s-body").innerHTML = `<div class="runfn"></div>`;
  await showFunction(opened);
  if (state.panel === mine) sub(); // its last line is known with its code
}

$("#s-back").onclick = () => {
  const p = state.trail.pop();
  if (!p) return;
  pickedCalls[p.node] = p.call;
  if (!state.drawn?.pos.has(p.node)) return openSide(p.node, true);
  state.openedFrom = state.trail.pop() || null;
  state.linksLit = true;
  select(p.node);
  pulse();
}; // in the graph too

$("#s-body").addEventListener("click", (e) => {
  const cn = e.target.closest("[data-call]");
  if (cn) {
    pickedCalls[state.panel.node] = +cn.dataset.call;
    return fillFunction(cardsById[state.panel.node]);
  }
  inPanel(e);
});

export function inPanel(e) {
  // a function named in a panel: open it
  const r = e.target.closest("[data-go]");
  if (!r || !cardsById[r.dataset.go]) return !!e.target.closest(".rbody");
  const from = () => {
    state.openedFrom = state.panel && state.panel.node !== r.dataset.go ? inPanelNow() : null;
  };
  if (state.drawn?.pos.has(r.dataset.go)) {
    if (!cardsById[r.dataset.go].entry) from();
    state.linksLit = true;
    if (!cardsById[r.dataset.go].entry) document.body.classList.add("side-open");
    select(r.dataset.go);
    pulse();
  } else if (cardsById[r.dataset.go].entry) {
    state.route = r.dataset.go;
    renderTree();
  } else {
    from();
    openSide(r.dataset.go);
  }
  return true;
}

$("#s-close").onclick = () => {
  closeSide();
  if (state.drawn) renderFlow();
};
