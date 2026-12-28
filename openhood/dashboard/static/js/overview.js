// Overview page.
import { $, METHOD_COLOUR, ZOOM_BUTTONS, colourTag, esc, statusColour } from "./html.js";
import { renderFlow } from "./live_graph.js";
import { mapPage, showMap } from "./map.js";
import { api, openRoute } from "./routes.js";
import { newFacts } from "./run_details.js";
import { goRuns } from "./runs.js";
import { APP } from "./server.js";
import { closeSide } from "./side_panel.js";
import { state } from "./state.js";
import { ago, dayTime, ms, place, refreshAges, shortFn, since } from "./words.js";

// what someone opening openhood wants first, on one screen: is it healthy, where does it fail, what does it reach outside, what is new
const overview = { raw: "", day: "", data: null, timer: 0 };

const SHORTEST_PERIOD = 2e6; // of the run times, in microseconds: the times under the chart are written to the second

const routeKey = (r) => `${r.method} ${r.path}`;

function spark(values, c) {
  // a line the size of a word: how a count went over the period of the runs
  if (values.length < 2 || !values.some(Boolean)) return `<div class="ospark"></div>`;
  const hi = Math.max(...values),
    at = (v, i) => `${(i / (values.length - 1)) * 100},${22 - (v / hi) * 20}`;
  const line = values.map(at).join(" "),
    id = `g${c.slice(1)}`;
  return (
    `<svg class="ospark" viewBox="0 0 100 24" preserveAspectRatio="none"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".45"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs>` +
    `<polygon points="0,24 ${line} 100,24" fill="url(#${id})"/><polyline points="${line}" style="stroke:${c}"/></svg>`
  );
}

function buckets(points, count = 28) {
  if (!points.length) return [[], []];
  const start = points[0][2],
    end = points.at(-1)[2],
    width = Math.max(1, (end - start) / count),
    runs = new Array(count).fill(0),
    bad = new Array(count).fill(0);
  for (const point of points) {
    const i = Math.min(count - 1, Math.floor((point[2] - start) / width));
    runs[i]++;
    bad[i] += point[4];
  }
  return [runs, bad];
}

function timeStrip(list, shortest, longest) {
  // a route's last runs, one tick each: its height is how long it took, red when it failed
  if (!list.length) return "";
  const height = (time) =>
    longest > shortest
      ? 3 + ((Math.log(Math.max(time, 1)) - Math.log(shortest)) / (Math.log(longest) - Math.log(shortest))) * 15
      : 10;
  return `<svg class="ostrip" viewBox="0 0 ${list.length * 4} 18" preserveAspectRatio="xMaxYMid meet">${list.map(([time, failed], i) => `<rect x="${i * 4}" y="${18 - height(time)}" width="2.5" height="${height(time)}" rx="1" class="${failed ? "f" : ""}"/>`).join("")}</svg>`;
}

export async function renderOverview() {
  const raw = await fetch("/api/overview")
      .then((x) => (x.ok ? x.text() : null))
      .catch(() => null),
    day = new Date().toDateString();
  const nothingToDraw = raw === null || chartDrag || (raw === overview.raw && day === overview.day); // the app does not answer, the chart is being dragged, or nothing is new
  if (nothingToDraw && $("#overview .ofit")) return refreshAges();
  Object.assign(overview, { raw, day });
  const data = (overview.data = raw ? JSON.parse(raw) : null),
    app = APP,
    R = app.routes,
    fmt = (n) => n.toLocaleString();
  const ran = new Map((data?.routes || []).map((r) => [routeKey(r), r])),
    hit = R.filter((r) => ran.has(routeKey(r))).length,
    pts = data?.points || [];
  const say = [app.summary, app.description].filter(Boolean).join(" · ").replace(/\s+/g, " ");
  const head = `<div class="ohead"><h2>${esc(app.name)}</h2>${app.version ? `<em>${esc(app.version)}</em>` : ""}${say ? `<span>${esc(say)}</span>` : ""}</div>`;
  const warnings = data?.warnings || {},
    warns = [
      [warnings.dropped?.length, "stopped being followed after 5,000 function calls"],
      [warnings.untraced?.length, "saved without functions: could not be followed"],
      [data?.lost, `could not be saved${data?.failed ? `: ${esc(data.failed)}` : ""}`],
    ].filter(([n]) => n);
  const warn = warns.length
    ? `<details class="owarn"><summary>${warns.length} warning${warns.length > 1 ? "s" : ""}</summary>${warns.map(([n, t]) => `<div><b>${fmt(n)}</b> run${n === 1 ? "" : "s"} ${t}</div>`).join("")}</details>`
    : "";
  // the numbers
  const [perRun, perBad] = buckets(pts),
    ext = data?.external || [],
    calls = ext.reduce((s, x) => s + x.times, 0),
    total = data?.total || 0,
    failed = data?.failed_total || 0;
  const tile = (label, value, line = "", cls = "", tag = "") =>
    `<div class="okpi ${cls}"><span class="ol">${label}${tag}</span><b>${value}</b>${line}</div>`; // the number alone; the two lines only for their colour and shape
  const kpis = `<div class="okpis">
    ${tile("Runs", fmt(total), spark(perRun, "#3b82f6"))}
    ${tile("Failed", fmt(failed), spark(perBad, "#ef4444"), failed ? "bad" : "")}
    ${tile("Routes run", `${fmt(hit)}<i> of ${fmt(R.length)}</i>`)}
    ${tile("Median time", data?.median_us != null ? ms(data.median_us / 1000) : "–")}
    ${tile("External", fmt(ext.length))}
    ${tile("Last run", data?.last ? since(data.last) : "–", "", "", data?.last_status ? colourTag(data.last_status, statusColour(data.last_status)) : "")}</div>`;

  // A. routes: failing first
  const all = pts.filter((p) => p[3] > 0).map((p) => p[3]),
    shortest = Math.min(...all, 1e9),
    longest = Math.max(...all, 1),
    byRoute = new Map();
  for (const p of pts) (byRoute.get(p[1]) || byRoute.set(p[1], []).get(p[1])).push([p[3], p[4]]);
  const rows = R.map((r) => ({ r, x: ran.get(routeKey(r)) })).sort(
    (p, q) => (q.x?.failed || 0) - (p.x?.failed || 0) || (q.x?.runs ?? -1) - (p.x?.runs ?? -1),
  );
  const routes = rows
    .map(
      ({
        r,
        x,
      }) => `<div class="ort${x ? "" : " never"}"><div class="two">${colourTag(r.method, METHOD_COLOUR[r.method] || "#a1a1aa")}<b>${esc(r.path)}</b></div>
    ${
      x
        ? `<span class="n">${fmt(x.runs)}</span><span class="n${x.failed ? " fail" : " zero"}">${fmt(x.failed)}</span><div class="os">${timeStrip((byRoute.get(x.id) || []).slice(-36), shortest, longest)}</div><span class="n">${ms(x.median_us / 1000)}</span>
      <span class="lt">${x.last_status ? colourTag(x.last_status, statusColour(x.last_status)) : ""}${since(x.last_at)}</span>`
        : `<span class="n zero">0</span><span></span><span></span><span></span><span class="lt zero">Never run</span>`
    }<span></span>
    <div class="ogo"><button data-oapi="${esc(routeKey(r))}">API</button>${x ? `<button data-omap="${esc(routeKey(r))}">Map</button><button data-oruns="${x.id}">Runs</button>` : ""}</div></div>`,
    )
    .join("");
  // B. errors: status codes and errors that left the app, by count
  const errs = [];
  for (const f of data?.failing || []) {
    for (const [st, n] of f.statuses)
      errs.push({ label: String(st), status: st, n, route: `${f.method} ${f.path}`, id: f.route_id });
    for (const e of f.errors)
      errs.push({
        label: e.exception.split(".").pop() + (e.code ? ` ${e.code}` : ""),
        n: e.n,
        route: `${f.method} ${f.path}`,
        id: f.route_id,
      });
  }
  errs.sort((p, q) => q.n - p.n);
  const emax = Math.max(1, ...errs.map((e) => e.n));
  const bar = (n, max, c) => `<div class="obar"><i style="width:${(100 * n) / max}%;--c:${c}"></i></div>`;
  const errorRows = errs
    .slice(0, 6)
    .map(
      (e) =>
        `<div class="obl" data-ofail="${e.id}"><div class="lbl">${typeof e.status === "number" ? colourTag(e.label, statusColour(e.status)) : `<b class="ec">${esc(e.label)}</b>`}<small>${esc(e.route)}</small></div>${bar(e.n, emax, typeof e.status === "number" ? statusColour(e.status) : "#ef4444")}<span class="n">${fmt(e.n)}</span></div>`,
    )
    .join("");
  // C. outside
  const xmax = Math.max(1, ...ext.map((x) => x.times));
  const extRows = ext
    .slice(0, 6)
    .map(
      (x) =>
        `<div class="obl" data-oext="1" title="${esc(`Functions: ${x.functions.map(shortFn).join(", ")}\nRoutes: ${x.routes.map((r) => `${r.method} ${r.path}`).join(", ")}`)}"><div class="lbl">${colourTag(place(x), "#f59e0b")}<small>in ${fmt(x.runs)} run${x.runs === 1 ? "" : "s"}</small></div>${bar(x.times, xmax, "#f59e0b")}<span class="n">${fmt(x.times)}</span></div>`,
    )
    .join("");
  // E. new
  const facts = (data?.new || [])
    .slice(0, 8)
    .flatMap((f) =>
      newFacts({ run: { method: f.method, route: f.route }, new: [f] }).flatMap((x) =>
        x.list.map(
          ([n, t]) =>
            `<div class="onf" data-onew="${f.route_id || 0}:${f.first_run_id || 0}"><b>${esc(x.who)}</b><div><span style="--c:${x.c}">${x.verb}</span> ${n ? `<code>${esc(n)}</code> ` : ""}<em>${esc(t)}</em></div><small data-since="${f.first_seen_at}">${ago(f.first_seen_at)}</small></div>`,
        ),
      ),
    )
    .slice(0, 8)
    .join("");
  const card = (cls, title, n, link, body, empty) =>
    `<section class="ocard ${cls}"><header><h4>${title}${n == null ? "" : `<span>${fmt(n)}</span>`}</h4>${link || ""}</header><div class="ob">${body || `<div class="inone">${empty}</div>`}</div></section>`;
  const more = (only, t) => `<button class="omore" data-oonly="${only}">${t}</button>`;
  const at = [...document.querySelectorAll("#overview .ob")].map((x) => x.scrollTop),
    told = $("#overview .owarn")?.open;
  $("#overview").innerHTML = `<div class="ofit">${head}${warn}${kpis}<div class="omain">
    ${card("oa", "Routes", R.length, "", R.length && `<div class="ort oh"><span>Route</span><span class="n">Runs</span><span class="n">Failed</span><span class="n">Last runs</span><span class="n">Median</span><span class="lt">Last run</span><span></span><span></span></div>${routes}`, "No routes.")}
    ${card("ob1", "Errors", errs.length, errs.length ? more("errors", "All") : "", errorRows, "No failing runs.")}
    ${card("oc", "External", ext.length, ext.length ? more("external", "All") : "", extRows, "No external calls.")}
    ${card("od", "Run times", pts.length, `<span class="olegend"><i></i>ran <i class="f"></i>failed</span>${pts.length ? ZOOM_BUTTONS.replace(/data-xz/g, "data-oz") : ""}`, pts.length ? `<div class="oscatter"></div>` : "", "No runs.")}
    ${card("oe", "New", null, facts ? more("new", "All") : "", facts, "Nothing new.")}</div></div>`;
  document.querySelectorAll("#overview .ob").forEach((x, i) => {
    x.scrollTop = at[i] || 0;
  });
  if (told && $("#overview .owarn")) $("#overview .owarn").open = true;
  drawTimes();
}

function drawTimes() {
  // every run: when it came (across), how long it took (up, by tens); wheel or buttons zoom in time, a drag moves, a click opens the run
  const el = $("#overview .oscatter"),
    pts = overview.data?.points || [];
  if (!el || !pts.length) return;
  const width = el.clientWidth,
    height = el.clientHeight,
    LEFT = 58,
    BOTTOM = 28,
    TOP = 14,
    RIGHT = 16;
  if (width < 50 || height < 50) return;
  const first = pts[0][2],
    last = pts.at(-1)[2],
    pad = Math.max((last - first) * 0.02, (SHORTEST_PERIOD - (last - first)) / 2),
    all = [first - pad, last + pad];
  const [start, end] = overview.view || all;
  overview.all = all;
  const times = pts.map((point) => Math.max(point[3], 1)),
    lowest = Math.floor(Math.log10(Math.min(...times))),
    highest = Math.max(lowest + 1, Math.ceil(Math.log10(Math.max(...times))));
  const toX = (t) => LEFT + ((t - start) / (end - start)) * (width - LEFT - RIGHT),
    toY = (time) => TOP + (1 - (Math.log10(Math.max(time, 1)) - lowest) / (highest - lowest)) * (height - TOP - BOTTOM);
  overview.X = { L: LEFT, R: width - RIGHT, t0: start, t1: end };
  let g = `<rect x="${LEFT}" y="${TOP}" width="${width - LEFT - RIGHT}" height="${height - TOP - BOTTOM}" class="pa"/>`;
  for (let e = lowest; e <= highest; e++) {
    const y = toY(10 ** e);
    g += `<line x1="${LEFT}" x2="${width - RIGHT}" y1="${y}" y2="${y}" class="gl"/><text x="${LEFT - 10}" y="${y + 3.5}" text-anchor="end">${ms(10 ** e / 1000)}</text>`;
  }
  const n = Math.max(2, Math.min(6, Math.floor((width - LEFT - RIGHT) / 150), Math.floor((end - start) / 1e6)));
  for (let k = 0; k <= n; k++) {
    const t = start + ((end - start) * k) / n,
      x = toX(t);
    g += `<line x1="${x}" x2="${x}" y1="${TOP}" y2="${height - BOTTOM}" class="gl v"/><text x="${x}" y="${height - 9}" text-anchor="${k === 0 ? "start" : k === n ? "end" : "middle"}">${esc(dayTime(t))}</text>`;
  }
  const shown = pts.filter((point) => point[2] >= start && point[2] <= end);
  const dots = shown
    .map(
      (point) =>
        `<circle cx="${toX(point[2]).toFixed(1)}" cy="${toY(point[3]).toFixed(1)}" r="4" class="${point[4] ? "f" : ""}" data-orun="${point[0]}" data-tip="${esc(`${dayTime(point[2])} · ${ms(point[3] / 1000)}${point[5] ? ` · ${point[5]}` : ""}`)}"/>`,
    )
    .join("");
  el.innerHTML =
    `<svg width="${width}" height="${height}"><defs><clipPath id="oclip"><rect x="${LEFT}" y="0" width="${width - LEFT - RIGHT}" height="${height}"/></clipPath></defs>${g}<g clip-path="url(#oclip)">${dots}</g></svg>` +
    `<div class="otip"></div>`;
}

function zoomTimes(factor, x) {
  // around the time under x; never past the runs on either side
  const [start, end] = overview.view || overview.all,
    width = overview.X.R - overview.X.L,
    at = start + (((x ?? overview.X.L + width / 2) - overview.X.L) / width) * (end - start),
    span = Math.min(overview.all[1] - overview.all[0], Math.max(SHORTEST_PERIOD, (end - start) * factor));
  let lo = at - (at - start) * (span / (end - start));
  lo = Math.max(overview.all[0], Math.min(lo, overview.all[1] - span));
  overview.view = span >= overview.all[1] - overview.all[0] ? null : [lo, lo + span];
  drawTimes();
}

$("#overview").addEventListener(
  "wheel",
  (e) => {
    const el = e.target.closest?.(".oscatter");
    if (!el) return;
    e.preventDefault();
    zoomTimes(Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.002)), e.clientX - el.getBoundingClientRect().left);
  },
  { passive: false },
);

let chartDrag = null;

$("#overview").addEventListener("pointerdown", (e) => {
  const el = e.target.closest(".oscatter");
  if (!el || e.button || e.target.closest(".xctl") || !overview.view) return;
  chartDrag = { x: e.clientX, view: [...overview.view], moved: false };
  el.setPointerCapture(e.pointerId);
});

$("#overview").addEventListener("pointermove", (e) => {
  const el = e.target.closest?.(".oscatter"),
    tip = el?.querySelector(".otip"),
    dot = e.target.closest?.("circle[data-tip]");
  if (tip) {
    tip.classList.toggle("on", !!dot && !chartDrag);
    if (dot) {
      const b = el.getBoundingClientRect(),
        d = dot.getBoundingClientRect();
      tip.textContent = dot.dataset.tip;
      tip.style.left = `${Math.min(b.width - tip.offsetWidth - 8, Math.max(8, d.left - b.left + d.width / 2 - tip.offsetWidth / 2))}px`;
      tip.style.top = `${d.top - b.top - tip.offsetHeight - 8}px`;
    }
  }
  if (!chartDrag) return;
  const dx = e.clientX - chartDrag.x;
  if (Math.abs(dx) > 3) chartDrag.moved = true;
  const [a, b] = chartDrag.view,
    dt = (-dx / (overview.X.R - overview.X.L)) * (b - a),
    lo = Math.max(overview.all[0], Math.min(a + dt, overview.all[1] - (b - a)));
  overview.view = [lo, lo + (b - a)];
  el?.classList.add("dragging");
  drawTimes();
});

function endDrag() {
  // after the click that follows, which must not open the run under the pointer
  const ended = chartDrag;
  if (ended)
    setTimeout(() => {
      if (chartDrag === ended) chartDrag = null;
    }, 0);
  $("#overview .oscatter")?.classList.remove("dragging");
}

addEventListener("pointerup", endDrag);

addEventListener("pointercancel", endDrag);

addEventListener("resize", () => {
  if (document.body.classList.contains("ov") && !state.card) drawTimes();
});

$("#overview").addEventListener("click", (e) => {
  const target = (k) => e.target.closest(`[data-${k}]`)?.dataset[k];
  if (target("oapi")) {
    return openRoute(api.routes.find((r) => `${r.method} ${r.full_path}` === target("oapi")).id);
  }
  if (target("omap")) {
    mapPage.from = state.route;
    Object.assign(mapPage, { route: target("omap"), pick: null });
    return showMap();
  }
  if (target("oruns")) return goRuns("", +target("oruns"));
  if (target("ofail")) return goRuns("errors", +target("ofail"));
  if (target("oext")) return goRuns("external");
  if (target("oonly")) return goRuns(target("oonly"));
  const zoomButton = e.target.closest("[data-oz]");
  if (zoomButton)
    return zoomButton.dataset.oz === "fit"
      ? ((overview.view = null), drawTimes())
      : zoomTimes(zoomButton.dataset.oz === "in" ? 1 / 1.4 : 1.4);
  if (target("orun")) {
    if (chartDrag?.moved) return;
    return goRuns("", 0, +target("orun"));
  }
  if (target("onew")) {
    const [route, run] = target("onew").split(":").map(Number);
    return goRuns("", route, run);
  }
});

export function showOverview() {
  state.card = null;
  document.body.classList.remove("api");
  renderFlow();
  closeSide();
  keepOverview();
}

export function keepOverview() {
  clearInterval(overview.timer);
  overview.timer = setInterval(() => {
    if (
      state.card ||
      !document.body.classList.contains("ov") ||
      document.body.classList.contains("rv") ||
      document.body.classList.contains("mv")
    )
      return clearInterval(overview.timer);
    if (!document.hidden) renderOverview();
  }, 3000);
}
