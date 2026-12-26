// Runs page: the list.
import { startCompare } from "./compare.js";
import { functionBox, showFunction } from "./function_panel.js";
import { $, METHOD_COLOUR, esc, statusTextColour } from "./html.js";
import { savedRun } from "./run.js";
import { runDetail } from "./run_details.js";
import { graphMoved, placeGraph, zoomKey } from "./saved_graph.js";
import { ask } from "./server.js";
import { closeSide } from "./side_panel.js";
import { lookNode, onCompare, onSavedRun, runsPage, state, stepsOf } from "./state.js";
import { ms, place, shortErr, timeAndDay } from "./words.js";

// from the overview to the page that has the details
export async function goRuns(only = "", route = 0, open = 0, step = null) {
  // step: the call of the run to show
  Object.assign(runsPage, { only, route });
  runsPage.open.clear();
  runsPage.pick = null;
  if (open) {
    runsPage.full[open] ||= await ask(`/api/saved?id=${open}`);
    if (runsPage.full[open]) runsPage.open.add(open);
  }
  if (step != null && runsPage.full[open]) {
    const run = savedRun(runsPage.full[open]),
      all = stepsOf(run.steps[step]?.node, run).map((s) => s.id);
    if (all.includes(step)) {
      runsPage.tab[open] = "graph";
      runsPage.pick = { run: open, steps: all, nth: all.indexOf(step) };
    }
  }
  await showRuns();
  if (!runsPage.full[open]) return;
  if (!$(`#runs [data-run-id="${open}"]`)) {
    // older than the first page: the list starts at it
    const older = await ask(logUrl(`&before=${open + 1}`));
    if (older) {
      Object.assign(runsPage, { runs: older.runs, more: older.more });
      renderRuns();
    }
  }
  $(`#runs [data-run-id="${open}"]`)?.scrollIntoView({ block: "start" });
}

const logUrl = (more) => `/api/runs?only=${runsPage.only}&route=${runsPage.route}${more}`;

export async function showRuns() {
  closeSide();
  state.card = null;
  document.body.classList.remove("api", "inv", "cv", "mv");
  document.body.classList.add("ov", "rv");
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "runs"));
  await loadRuns();
  clearInterval(runsPage.timer);
  runsPage.timer = setInterval(() => {
    if (!document.body.classList.contains("rv")) return clearInterval(runsPage.timer);
    if (!document.hidden) runsPage.last ? addNewRuns() : loadRuns();
  }, 1500);
}

async function loadRuns(more = false) {
  const asked = (runsPage.asked = {}),
    answer = await ask(logUrl(more ? `&before=${runsPage.runs.at(-1).id}` : ""));
  if (runsPage.asked !== asked) return; // another filter was clicked since
  if (!answer) {
    Object.assign(runsPage, runsPage.shown);
    return renderRuns();
  }
  Object.assign(runsPage, answer, more ? { runs: [...runsPage.runs, ...answer.runs], last: runsPage.last } : {}, {
    shown: { only: runsPage.only, route: runsPage.route },
  });
  renderRuns();
}

async function addNewRuns() {
  if (runsPage.adding) return;
  runsPage.adding = true;
  try {
    for (let more = true; more; ) {
      // 100 at a time
      const asked = runsPage.asked,
        answer = await ask(logUrl(`&after=${runsPage.last}`));
      if (!answer || runsPage.asked !== asked) return;
      if (answer.last < runsPage.last) return void (await loadRuns()); // the runs were deleted: they are numbered from 1 again
      const isNew = answer.runs.length || answer.total !== runsPage.total || runsPage.day !== new Date().toDateString();
      const have = new Set(runsPage.runs.map((run) => run.id));
      Object.assign(runsPage, {
        runs: [...answer.runs.filter((run) => !have.has(run.id)), ...runsPage.runs],
        last: answer.last,
        total: answer.total,
        routes: answer.routes,
      });
      more = answer.more;
      if (isNew) renderRuns();
    }
  } finally {
    runsPage.adding = false;
  }
}

const PLAIN_KINDS = new Set(
  "JSON List Text Number Boolean Form File Image Page Stream Redirect Parameters Headers Messages Data"
    .split(" ")
    .concat("Validation error"),
); // the other labels are the project's classes, or a type such as audio/mpeg

const kindCell = (t, tip) =>
  `<div title="${esc(tip || "")}"><b class="${!t || t === "Nothing" ? "none" : PLAIN_KINDS.has(t) || t.includes("/") ? "" : "cls"}">${esc(t || "–")}</b></div>`;

// the first name, and how many others: all of them under the pointer
const pills = (list, colourOf) => {
  if (!list.length) return `<div><b class="none">–</b></div>`;
  const times = (count) => (count ? `× ${count}` : ""),
    [name, count] = list[0],
    all = list.map(([name, count]) => `${name} ${times(count)}`.trim()).join("\n");
  return `<div class="pills" title="${esc(all)}"><span class="pill2" style="--c:${colourOf(name)}"><span>${esc(name)}</span>${count ? `<i>${times(count)}</i>` : ""}</span>${list.length > 1 ? `<span class="pill2 others">+${list.length - 1}</span>` : ""}</div>`;
};

function runRow(run) {
  const cell = (v, tip = "") => `<div${tip ? ` title="${esc(tip)}"` : ""}><b>${esc(v)}</b></div>`,
    none = () => `<div><b class="none">–</b></div>`;
  const tag = (t, c) => `<span class="tag" style="--c:${c}">${esc(t)}</span>`,
    [t, day] = timeAndDay(run.started_at);
  const errs = new Map();
  for (const error of run.errors) errs.set(shortErr(error), !!errs.get(shortErr(error)) || !error.caught); // class -> was one of them not handled
  return `<div class="runrow${runsPage.open.has(run.id) ? " open" : ""}${runsPage.cmpFrom === run.id ? " cfrom" : ""}" data-run-id="${run.id}">${cell(day === "Today" ? t : `${day}, ${t.slice(0, 5)}`)}
    <div class="two">${tag(run.method, METHOD_COLOUR[run.method] || "#a1a1aa")}${cell(run.route, run.path)}</div>
    ${kindCell(run.input_label, run.input || (run.path !== run.route ? run.path : ""))}
    ${run.status ? tag(run.status, statusTextColour(run.status)) : none()}
    ${run.stopped ? cell("Stopped") : kindCell(run.output_label, run.output)}
    ${pills(
      [...errs].sort((a, b) => b[1] - a[1]).map(([n]) => [n, 0]),
      (n) => (errs.get(n) ? "#f87171" : "#a1a1aa"),
    )}
    ${pills(
      run.external.map((address) => [place(address), address.count]),
      () => "#fbbf24",
    )}
    <div class="num2"><b>${ms(run.duration_us / 1000)}</b></div><span></span>
    <div class="ogo"><button data-cmp="${run.id}" class="${runsPage.cmpFrom === run.id ? "on" : ""}">${runsPage.cmpFrom === run.id ? "Cancel" : runsPage.cmpFrom ? "Compare with" : "Compare"}</button></div></div>`;
}

export function renderRuns() {
  runsPage.day = new Date().toDateString();
  const chip = (key, title, count) =>
      `<button class="ichip${runsPage.only === key ? " on" : ""}" data-only="${key}">${title}${count == null ? "" : ` <b>${count.toLocaleString()}</b>`}</button>`,
    el = $("#runs"),
    scrolled = el.scrollTop,
    top = el.getBoundingClientRect().top;
  const read =
      scrolled && [...el.querySelectorAll("[data-run-id]")].find((line) => line.getBoundingClientRect().bottom > top),
    readAt = read && read.getBoundingClientRect().top; // the first line in sight: it stays there
  const head = `<div class="runrow head">${["Time", "Route", "Input", "Status", "Returned", "Errors", "External calls", "Run time"].map((title) => `<div${title === "Run time" ? ` class="num2"` : ""}>${title}</div>`).join("")}<span></span><span></span></div>`;
  const rows = runsPage.runs.map(
    (run) => runRow(run) + (runsPage.open.has(run.id) && runsPage.full[run.id] ? runDetail(runsPage.full[run.id]) : ""),
  );
  const down = el.querySelector("[data-xside]")?.scrollTop || 0,
    sideKey = () =>
      runsPage.pick && [runsPage.pick.run, runsPage.pick.steps[runsPage.pick.nth], runsPage.tab.side].join();
  el.innerHTML = `<div class="ihead"><h2>Runs</h2>
      ${chip("", "All", runsPage.total)}${chip("new", "New")}${chip("errors", "Errors")}${chip("external", "External")}
      ${routeMenu()}</div>
    ${
      rows.length
        ? `<div class="rtable">${head}
      ${rows.join("")}</div>`
        : `<div class="inone">${runsPage.failed ? `Runs are not saved: ${esc(runsPage.failed)}` : runsPage.shown ? "No runs." : "The app does not answer."}</div>`
    }
    ${runsPage.more ? `<button class="ichip rmore" data-more>Older runs</button>` : ""}${runsPage.file ? `<div class="rfile">${esc(runsPage.file)}</div>` : ""}`;
  el.scrollTop = scrolled;
  const again = read && el.querySelector(`[data-run-id="${read.dataset.runId}"]`);
  if (again) el.scrollTop += again.getBoundingClientRect().top - readAt;
  el.querySelectorAll(".xg").forEach(placeGraph);
  if (runsPage.pick && functionBox()) showFunction(lookNode());
  const now = sideKey(),
    side = el.querySelector("[data-xside]");
  if (side) {
    if (now === runsPage.sideAt) side.scrollTop = down;
    runsPage.sideAt = now;
  }
}

$("#runs").addEventListener("click", async (e) => {
  const callNumber = e.target.closest(".runfn [data-call]");
  if (callNumber) {
    runsPage.pick.nth = +callNumber.dataset.call;
    return renderRuns();
  }
  if (e.target.closest(".runfn")) return;
  const cardClicked = e.target.closest("[data-steps]");
  if (cardClicked) {
    const [run, steps] = cardClicked.dataset.steps.split(":"),
      list = steps.split(",").map(Number),
      again = runsPage.pick?.run === +run && runsPage.pick.steps[0] === list[0];
    runsPage.pick = again ? null : { run: +run, steps: list, nth: 0 };
    return renderRuns();
  }
  if (e.target.closest("[data-xclose]")) {
    runsPage.pick = null;
    return renderRuns();
  }
  const nth = e.target.closest("[data-nth]");
  if (nth) {
    runsPage.pick.nth = +nth.dataset.nth;
    return renderRuns();
  }
  const zoomButton = e.target.closest("[data-xz]"),
    graph = e.target.closest(".xg");
  if (zoomButton) return zoomKey(zoomButton, graph);
  if (graph) {
    if (!graphMoved && runsPage.pick) {
      runsPage.pick = null;
      renderRuns();
    }
    return;
  } // a click beside the cards closes the panel
  const filter = e.target.closest("[data-only]");
  if (filter) {
    runsPage.only = filter.dataset.only;
    return loadRuns();
  }
  if (e.target.closest("[data-more]")) return loadRuns(true);
  const tab = e.target.closest("[data-tab]");
  if (tab) {
    const [id, k] = tab.dataset.tab.split(":");
    runsPage.tab[id] = k;
    return renderRuns();
  }
  const folded = e.target.closest("[data-fcall]");
  if (folded) {
    const k = folded.dataset.fcall;
    runsPage.calls.has(k) ? runsPage.calls.delete(k) : runsPage.calls.add(k);
    return renderRuns();
  }
  const compareButton = e.target.closest("[data-cmp]");
  if (compareButton) {
    const id = +compareButton.dataset.cmp;
    if (runsPage.cmpFrom && runsPage.cmpFrom !== id) return startCompare(runsPage.cmpFrom, id);
    runsPage.cmpFrom = runsPage.cmpFrom ? 0 : id;
    return renderRuns();
  }
  const line = e.target.closest("[data-run-id]");
  if (!line) return;
  const id = +line.dataset.runId;
  if (runsPage.cmpFrom) {
    if (id !== runsPage.cmpFrom) return startCompare(runsPage.cmpFrom, id);
    runsPage.cmpFrom = 0;
    return renderRuns();
  } // picking the second run
  if (runsPage.open.delete(id)) return renderRuns();
  runsPage.full[id] ||= await ask(`/api/saved?id=${id}`);
  if (runsPage.full[id]) runsPage.open.add(id);
  renderRuns();
});

// the route the runs are filtered by: a button, and the list it opens
function routeMenu() {
  const cur = runsPage.routes.find((route) => route.id === runsPage.route),
    total = runsPage.routes.reduce((a, route) => a + route.runs, 0);
  const item = (id, label, count, method) =>
    `<button class="rpi${id === runsPage.route ? " on" : ""}" data-rsel="${id}" role="option" aria-selected="${id === runsPage.route}">${method ? `<span class="tag" style="--c:${METHOD_COLOUR[method] || "#a1a1aa"}">${esc(method)}</span>` : ""}<span class="p">${esc(label)}</span><b>${count.toLocaleString()}</b></button>`;
  return `<div class="rpick${runsPage.pickOpen ? " open" : ""}"><div class="rpbox"><button class="rpb" data-rpick aria-haspopup="listbox" aria-expanded="${!!runsPage.pickOpen}">${cur ? `<span class="tag" style="--c:${METHOD_COLOUR[cur.method] || "#a1a1aa"}">${esc(cur.method)}</span>${esc(cur.path)}` : "All routes"}<svg class="chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button>
    ${runsPage.pickOpen ? `<div class="rpmenu" role="listbox">${item(0, "All routes", total)}${runsPage.routes.map((route) => item(route.id, route.path, route.runs, route.method)).join("")}</div>` : ""}</div></div>`;
}

$("#runs").addEventListener(
  "click",
  (e) => {
    if (e.target.closest("[data-rpick]")) {
      runsPage.pickOpen = !runsPage.pickOpen;
      return renderRuns();
    }
    const sel = e.target.closest("[data-rsel]");
    if (sel) {
      runsPage.pickOpen = false;
      if (+sel.dataset.rsel !== runsPage.route) {
        runsPage.route = +sel.dataset.rsel;
        return loadRuns();
      }
      return renderRuns();
    }
  },
  true,
);

document.addEventListener("pointerdown", (e) => {
  if (runsPage.pickOpen && !e.target.closest(".rpick")) {
    runsPage.pickOpen = false;
    renderRuns();
  }
});

addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !onSavedRun() || onCompare()) return;
  if (runsPage.pickOpen) runsPage.pickOpen = false;
  else if (runsPage.cmpFrom) runsPage.cmpFrom = 0;
  else return;
  renderRuns();
});
