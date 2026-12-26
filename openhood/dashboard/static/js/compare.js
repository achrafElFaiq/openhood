// Compare page.
import { fillFunction, functionBox, showFunction } from "./function_panel.js";
import { $, METHOD_COLOUR, esc, statusColour } from "./html.js";
import { savedRun } from "./run.js";
import { cameras, execGraph, graphMoved, placeGraph, zoomKey } from "./saved_graph.js";
import { ask } from "./server.js";
import { closeSide } from "./side_panel.js";
import { comparePage, lookNode, looked, runsPage, state } from "./state.js";
import { hideBox } from "./value_box.js";
import { ms, timeAndDay } from "./words.js";

export async function startCompare(a, b) {
  const [first, second] = await Promise.all(
    [a, b].map(async (id) => (runsPage.full[id] ||= await ask(`/api/saved?id=${id}`))),
  );
  if (!first || !second) return;
  Object.assign(comparePage, { d: [first, second], picks: [null, null] });
  runsPage.cmpFrom = 0;
  for (const k in cameras) if (k[0] === "c") delete cameras[k];
  showCompare();
}

export function showCompare() {
  closeSide();
  state.card = null;
  hideBox();
  document.body.classList.remove("api", "inv", "rv", "mv");
  document.body.classList.add("ov", "cv");
  $('#topbar [data-view="compare"]').hidden = false;
  document
    .querySelectorAll("#topbar [data-view]")
    .forEach((b) => b.classList.toggle("on", b.dataset.view === "compare"));
  renderCompare();
}

function setLook(half) {
  // the panel worked on: the half under the pointer
  const pick = comparePage.picks[half],
    saved = comparePage.d[half];
  looked.half = half;
  if (!pick || !saved) return;
  const run = savedRun(saved);
  Object.assign(looked, { run, node: run.steps[pick.steps[pick.nth]]?.node, rid: saved.run.id });
}

export function renderCompare() {
  const el = $("#cmpv"),
    keep = [0, 1].map((half) => {
      const panel = el.querySelector(`.chalf[data-half="${half}"] [data-xside]`);
      return panel && [panel.dataset.k, panel.scrollTop];
    });
  const head = (run) => {
    const [t, day] = timeAndDay(run.started_at);
    return `<header class="chead"><span class="tag" style="--c:${METHOD_COLOUR[run.method] || "#a1a1aa"}">${esc(run.method)}</span><span>${esc(run.route)}</span><span class="cm">${day === "Today" ? t : `${day}, ${t}`}</span>${run.status ? `<span class="tag" style="--c:${statusColour(run.status)}">${run.status}</span>` : ""}${run.stopped ? `<span class="cm">Stopped</span>` : ""}<span class="cm">${ms(run.duration_us / 1000)}</span></header>`;
  };
  el.innerHTML = comparePage.d
    .map(
      (saved, half) =>
        `<section class="chalf" data-half="${half}">${head(saved.run)}${execGraph(saved, comparePage.picks[half], `c${half}:${saved.run.id}`)}</section>`,
    )
    .join("");
  el.querySelectorAll(".xg").forEach(placeGraph);
  fillHalves(keep);
}

async function fillHalves(keep) {
  for (const half of [0, 1]) {
    if (!comparePage.picks[half]) continue;
    setLook(half);
    const card = lookNode();
    if (!card || !functionBox()) continue;
    await showFunction(card);
    setLook(half);
    fillFunction(card);
    const side = $(`#cmpv .chalf[data-half="${half}"] [data-xside]`);
    if (side && keep[half]?.[0] === side.dataset.k) side.scrollTop = keep[half][1];
  }
}

for (const type of ["pointerover", "pointerdown"])
  $("#cmpv").addEventListener(type, (e) => {
    const half = e.target.closest(".chalf");
    if (half) setLook(+half.dataset.half);
  });

$("#cmpv").addEventListener("click", (e) => {
  const half = e.target.closest(".chalf");
  if (!half) return;
  const number = +half.dataset.half;
  const callNumber = e.target.closest(".runfn [data-call]");
  if (callNumber) {
    comparePage.picks[number].nth = +callNumber.dataset.call;
    return renderCompare();
  }
  if (e.target.closest(".runfn")) return;
  const cardClicked = e.target.closest("[data-steps]");
  if (cardClicked) {
    const [run, steps] = cardClicked.dataset.steps.split(":"),
      list = steps.split(",").map(Number),
      again = comparePage.picks[number]?.steps[0] === list[0];
    comparePage.picks[number] = again ? null : { run: +run, steps: list, nth: 0 };
    return renderCompare();
  }
  if (e.target.closest("[data-xclose]")) {
    comparePage.picks[number] = null;
    return renderCompare();
  }
  const zoomButton = e.target.closest("[data-xz]"),
    graph = e.target.closest(".xg");
  if (zoomButton) return zoomKey(zoomButton, graph);
  if (graph && !graphMoved && comparePage.picks[number]) {
    comparePage.picks[number] = null;
    renderCompare();
  } // a click beside the cards closes the panel
});
