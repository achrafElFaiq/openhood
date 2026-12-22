const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const G = await (await fetch("/api/graph")).json();
const LIVE = await (await fetch("/api/live")).json();      // is the app running, and its OpenAPI document
const APP = LIVE.live ? await (await fetch("/api/app")).json() : null;      // what the app says about itself; null for `openhood /path`, which has no running app

// colour = kind of object (fixed palette)
const KIND = {
  module:    ["#f472b6", "File", "files"],
  class:     ["#c084fc", "Class", "classes"],
  function:  ["#60a5fa", "Function", "functions"],
  method:    ["#22d3ee", "Method", "methods"],
  variable:  ["#fb923c", "Variable", "variables"],
  attribute: ["#fbbf24", "Attribute", "attributes"],
  external:  ["#a1a1aa", "Library object", "library objects"],
  library:   ["#52525b", "Library (black box)", "library boxes"],
};
const colorOf = (n) => (KIND[n.kind] || KIND.external)[0];
const N = Object.fromEntries(G.nodes.map((n) => [n.id, n]));
const OUT = {}, IN = {};
for (const e of G.edges) { (OUT[e.source] ||= []).push(e); (IN[e.target] ||= []).push(e); }
const showStd = false;               // standard-library objects stay hidden
const visible = (n) => n && (showStd || !n.stdlib);
const label = (n) => n.kind === "external" ? n.full_name : n.name;
const shortId = (n) => n.kind === "external" ? n.full_name : n.id;
const where = (n) => n.file ? `${n.file}:${n.line}${n.end_line && n.end_line !== n.line ? "–" + n.end_line : ""}` : "";

document.title = `${G.name} · openhood`;

// ------------------------------------------------------------------ theme

$("#theme-toggle").onclick = () => { const t = document.documentElement.dataset.theme === "light" ? "dark" : "light"; document.documentElement.dataset.theme = t; localStorage.setItem("cba-theme", t); };

// ------------------------------------------------------------------ the code, piece by piece
// every line of a file belongs to one item: its <module> code, its __main__ block, a class body, a function or a method
const ITEM = (n) => n && ["module", "main", "class", "function", "method", "library"].includes(n.kind);
const FLOW = new Set(["calls", "instantiates", "passes", "returns", "overridden_by", "registers", "implicit", "into_library", "library_runs", "in_memory", "wrapped_by"]);      // the last two: read from the objects of the started app
const SURE = new Set(["calls", "instantiates", "into_library"]);
const toItem = (id) => { const t = N[id]; if (!t) return null; if (t.kind === "class") return N[id + ".__init__"] ? id + ".__init__" : id; return ITEM(t) ? id : null; };
const OUTI = {}, INI = {};
{
  const best = {};
  for (const e of G.edges) {
    if (!FLOW.has(e.kind) || !ITEM(N[e.source])) continue;
    const t = toItem(e.target);
    if (!t || t === e.source) continue;
    const k = e.source + ">" + t, sure = SURE.has(e.kind) || !!e.only;
    if (best[k] && (best[k].sure || !sure)) continue;
    best[k] = { a: e.source, b: t, kind: e.kind, origin: e.origin, lines: e.sites.map((x) => x.line), sure, line: e.sites[0]?.line || 0, args: (e.sites[0]?.args || []).filter(([, v]) => v !== ""), text: e.sites[0]?.text || "" };
  }
  for (const l of Object.values(best)) { (OUTI[l.a] ||= []).push(l); (INI[l.b] ||= []).push(l); }
  for (const k in OUTI) OUTI[k].sort((x, y) => x.line - y.line);
}
KIND.main = ["#f472b6", "Main block", "main blocks"];

let current = null;
let apiMode = false, apiRoute = null;
const FN = (n) => n.kind === "function" || n.kind === "method";
const renderTree = () => renderRoutes();
$("#tree").addEventListener("click", (e) => {
  const pl = e.target.closest("[data-run]");
  if (pl) return play(pl.dataset.run);
  const ex = e.target.closest("[data-ex]"); if (ex) return void ex.closest(".ex").classList.toggle("alt", !!ex.dataset.ex);
  const more = e.target.closest(".more");
  if (more) { const el = more.previousElementSibling, n = el.children.length; el.hidden = !el.hidden; more.textContent = el.hidden ? `Show ${n.toLocaleString()} more` : "Show less"; return; }
  if (inPanel(e)) return;
  const rt = e.target.closest("[data-route]");
  if (rt) apiRoute === rt.dataset.route ? foldRow() : openRow(rt.dataset.route);
});
$("#tree").addEventListener("input", (e) => { if (e.target.dataset.f && e.target.type !== "file") (FORM[apiRoute] ||= {})[e.target.dataset.f] = e.target.value; });
$("#tree").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.dataset.f && (e.metaKey || e.ctrlKey || e.target.tagName === "INPUT")) { e.preventDefault(); play(apiRoute); } });
$("#tree").addEventListener("toggle", (e) => { const k = e.target.open && e.target.querySelector(":scope > .kids[data-refs]:empty"); if (!k) return;
  const refs = JSON.parse(k.dataset.refs); k.innerHTML = refs.map((f) => (refs.length > 1 ? `<div class="st">${esc(refName(f))}</div>` : "") + schemaFields({ $ref: f })).join(""); }, true);
$("#tree").addEventListener("submit", (e) => e.preventDefault());
const slide = (el, back) => el.animate([{ height: 0, opacity: 0, paddingTop: 0, paddingBottom: 0 }, { height: `${el.offsetHeight}px`, opacity: 1 }], { duration: 220, easing: "cubic-bezier(.3, 0, .2, 1)", direction: back ? "reverse" : "normal", fill: back ? "forwards" : "none" }).finished;
function openRow(id) { apiRoute = id; renderTree(); const el = $("#tree .rbody"); if (el && !still.matches) slide(el); }
async function foldRow() { const el = $("#tree .rbody"), id = apiRoute; if (el && !still.matches && !document.hidden) await slide(el, true); if (apiRoute === id) { apiRoute = null; renderTree(); } }
function setBig(on) {              // the routes: one big card, or the side bar next to the graph; the card moves from one place to the other
  const el = $("#explorer"), was = document.body.classList.contains("apidoc"); if (was === on) return;
  const box = () => { const b = el.getBoundingClientRect(); return { position: "fixed", margin: 0, left: `${b.left}px`, top: `${b.top}px`, width: `${b.width}px`, height: `${b.height}px` }; }, from = box();
  document.body.classList.toggle("apidoc", on); const to = box();
  if (!still.matches && !document.hidden && parseFloat(from.width) && parseFloat(to.width)) el.animate([from, to], { duration: 420, easing: "cubic-bezier(.5, 0, .2, 1)" });
}
$("#search").addEventListener("input", renderTree);
$("#to-doc").onclick = () => {    // from a run back to the page of its route; what was typed stays
  closeSide(); if (!apiRoute && RUN) { apiRoute = RUN.route; renderTree(); }
  setBig(true); $("#tree .ropen")?.scrollIntoView({ block: "start" });
};

// ------------------------------------------------------------------ center: the flow of the selected item
const canvas = $("#canvas"), world = $("#world"), svg = $("#edges");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const ZMIN = 0.01;               // low enough for the whole of the largest graph
let view = { x: 0, y: 0, k: 1 };
const apply = () => (world.style.transform = `translate(${view.x}px,${view.y}px) scale(${view.k})`);
let drag = null, dragged = false;
canvas.addEventListener("mousedown", (e) => { if (e.target.closest(".card")) return; settle(); dragged = false; drag = { x: e.clientX - view.x, y: e.clientY - view.y }; canvas.classList.add("dragging"); });
addEventListener("mousemove", (e) => { if (!drag) return; if (Math.hypot(e.movementX, e.movementY) > 1) { dragged = true; hold(); } view.x = e.clientX - drag.x; view.y = e.clientY - drag.y; apply(); });
addEventListener("mouseup", () => { drag = null; canvas.classList.remove("dragging"); });
canvas.addEventListener("click", (e) => { if (dragged || !lit || e.target.closest(".card, #rightctl")) return; lit = false; current = "api"; closeSide(); renderFlow(false); });
canvas.addEventListener("wheel", (e) => { e.preventDefault(); hold();
  const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
  const k = Math.min(2.5, Math.max(ZMIN, view.k * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015))));
  view.x = mx - (mx - view.x) * (k / view.k); view.y = my - (my - view.y) * (k / view.k); view.k = k; apply(); }, { passive: false });
const zoomBy = (f) => { hold(); const cx = canvas.clientWidth / 2, cy = canvas.clientHeight / 2, k = Math.min(2.5, Math.max(ZMIN, view.k * f));
  view.x = cx - (cx - view.x) * (k / view.k); view.y = cy - (cy - view.y) * (k / view.k); view.k = k; apply(); };
$("#zin").onclick = () => zoomBy(1.2); $("#zout").onclick = () => zoomBy(1 / 1.2); $("#zfit").onclick = () => moveTo(camera());
addEventListener("resize", () => { if (shown) { settle(); shown.width = canvas.clientWidth; view = camera(); apply(); } });

// The graph is the last run and nothing else: one card for each function, drawn in the order they started. Nothing is read from the code.
let RUN = null;                  // the last run: {route, steps, nodes: node -> what to show on its card, in the order they started, links: "a>b" -> {a, b}, response}
let lit = false;                 // a node was clicked: its links stand out
let shown = null;                // what is drawn: {run, pos, links, box}
const els = new Map();           // card elements by node
function camera() {               // the whole graph, centred in the space left by the panel
  const L = 28, R = canvas.clientWidth - 28, T = 28, B = canvas.clientHeight - 64, b = shown.box;
  const k = Math.min(1.1, Math.max(ZMIN, Math.min((R - L) / b.w, (B - T) / b.h)));
  return { k, x: (L + R) / 2 - (b.x + b.w / 2) * k, y: (T + B) / 2 - (b.y + b.h / 2) * k };
}
function keepInView() {           // nothing opened or closed: the view stays as the user left it, shifted only when the selected node is out of sight
  const c = lit && shown.pos.get(current), { k } = view;
  if (!c) return { ...view };
  const at = (p, size, v, from, to) => (p * k + v < from ? from - p * k : (p + size) * k + v > to ? to - (p + size) * k : v);
  return { k, x: at(c.x, CW, view.x, 20, canvas.clientWidth - 20), y: at(c.y, CH, view.y, 24, canvas.clientHeight - 64) };
}
function dress(el, id, run) {     // what a run adds to a card: its state, its time, its number, a call to the outside
  const w = run?.nodes.get(id);
  for (const c of ["ran", "now", "bad"]) el.classList.toggle(c, w?.state === c);
  w?.text ? (el.dataset.t = w.text) : delete el.dataset.t;
  const put = (cls, text) => { let b = el.querySelector(`.${cls}`); if (!text) return b?.remove(); if (!b) { b = document.createElement("span"); b.className = cls; el.append(b); } if (b.textContent !== text) b.textContent = text; };
  put("num", w?.no || ""); put("ext", run?.ext.has(id) ? "External" : "");
}
const light = () => { for (const [id, el] of els) { el.classList.toggle("sel", id === current); dress(el, id, RUN); } };
const pulse = (el = els.get(current)) => {
  if (!el || still.matches || el.getAnimations().some((a) => a.id === "pulse")) return;
  el.animate([{ transform: "scale(1)" }, { transform: "scale(1.05)" }, { transform: "scale(1)" }], { id: "pulse", duration: 260, easing: "ease-out" });
};
let motion = null;               // the running move of the camera: {raf}
const settle = () => { if (motion) { cancelAnimationFrame(motion.raf); motion = null; } };
const hold = () => { settle(); if (RUN && !RUN.done) RUN.held = true; };      // the user moved the view while it is drawn: it is theirs
function drawAt(pos) {
  for (const [id, p] of pos) { const st = els.get(id).style; st.left = p.x + "px"; st.top = p.y + "px"; }
  svg.innerHTML = edgesHtml(pos);
}
function moveTo(to) {            // zoom and centre move together, so the view glides
  if (motion) { cancelAnimationFrame(motion.raf); motion = null; }
  if (still.matches || document.hidden) { view = to; apply(); return; }
  const a = { ...view }, W = canvas.clientWidth / 2, H = canvas.clientHeight / 2, t0 = performance.now(), MS = 480;
  const mid = (v) => [(W - v.x) / v.k, (H - v.y) / v.k], [ax, ay] = mid(a), [bx, by] = mid(to);
  const step = (now) => {
    const t = Math.min(1, Math.max(0, (now - t0) / MS)), e = t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2, k = a.k * (to.k / a.k) ** e;
    view = { k, x: W - (ax + (bx - ax) * e) * k, y: H - (ay + (by - ay) * e) * k }; apply();
    if (t < 1) motion.raf = requestAnimationFrame(step); else { motion = null; view = to; apply(); }
  };
  motion = { raf: requestAnimationFrame(step) };
}
const CW = 230, CH = 44, GAP = 90, DY = 18;
const TAG = { function: "fn", method: "method", class: "class", module: "module", main: "main", run: "route" };
const mctx = document.createElement("canvas").getContext("2d");
const tw = (t, font) => { mctx.font = font; return mctx.measureText(t).width; };
function cardParts(id) {          // what a card shows: kind tag, full name, owner and location
  const n = N[id];
  if (n.kind === "run") return { n, tag: "route", name: n.name, sub: "", c: "#f472b6" };
  const owner = n.kind === "method" ? (n.full || n.id).split(".").slice(-2, -1)[0] : null;
  const name = n.kind === "module" ? n.file.split("/").pop() : n.kind === "main" ? `${n.file.split("/").pop()} __main__` : n.name;
  return { n, tag: TAG[n.kind] || n.kind, owner, name, sub: `${n.file}:${n.line}`, c: colorOf(n) };
}
const wrapName = (t) => esc(t).replace(/([._])/g, "$1<wbr>");     // long names break at . and _ instead of being cut
function card(id) {         // a pill: the function's name(), a file's name, a class name
  const q = cardParts(id), n = q.n;
  const file = n.kind === "module" || n.kind === "main" || n.kind === "run";
  if (n.kind === "library") return `<div class="card libbox" data-id="${esc(id)}" style="--c:#71717a;width:${CW}px;height:${CH}px">`
    + `<svg viewBox="0 0 24 24"><path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/></svg><span class="lt"><em>${n.name === n.package ? "" : `${esc(n.package)} · `}library</em><b>${esc(n.name)}</b></span></div>`;
  const text = FN(n) ? `${n.name}()` : n.kind === "class" ? n.name : n.kind === "main" ? `${n.file.split("/").pop()} · __main__` : n.kind === "run" ? n.name : n.file.split("/").pop();
  return `<div class="card pill${file ? " file" : ""}" data-id="${esc(id)}" style="--c:${q.c};width:${CW}px;height:${CH}px"><span class="nm">${wrapName(text)}</span></div>`;
}
function edgesHtml(pos, links = shown.links, at = lit && pos.has(current) ? current : null) {
  const mid = CH / 2;
  return links.map((l) => {
    const a = pos.get(l.a), b = pos.get(l.b), hot = at && (l.a === at || l.b === at);
    let d, tip = `M${b.x},${b.y + mid} l-7,-4 l0,8 z`;
    if (l.a === l.b) { d = `M${a.x + CW - 46},${a.y} c0,-28 -50,-28 -50,-5`; tip = `M${a.x + CW - 96},${a.y} l-4,-7 l8,0 z`; }      // it called itself
    else if (b.x > a.x) { const m = Math.max(36, (b.x - a.x - CW) / 2); d = `M${a.x + CW},${a.y + mid} C${a.x + CW + m},${a.y + mid} ${b.x - m},${b.y + mid} ${b.x},${b.y + mid}`; }
    else { const x0 = a.x === b.x ? a.x + CW : a.x, m = a.x === b.x ? 64 : -44; d = `M${x0},${a.y + mid} C${x0 + m},${a.y + mid} ${b.x + CW + 64},${b.y + mid} ${b.x + CW + 6},${b.y + mid}`; tip = `M${b.x + CW},${b.y + mid} l7,-4 l0,8 z`; }      // back to a card on the left, or in the same column
    return `<g class="lk ran${hot ? " hot" : ""}"${hot ? ` style="--c:${cardParts(at).c}"` : ""}><path class="ln" d="${d}"/><path class="head" d="${tip}"/></g>`;
  }).join("");
}
// Left to right: who called whom. Top to bottom: the order they started. A card gets its place when it appears, next to the one that
// called it first and under what is already in its column, and never moves after that.
function layout(run = RUN) {
  const links = [...run.links.values()], pos = run.pos;
  for (const id of run.nodes.keys()) if (!pos.has(id)) {
    const by = pos.get(run.first.get(id)), d = by ? by.d + 1 : 0, y = Math.max(run.free[d] ?? 0, by ? by.y : 0);
    pos.set(id, { x: d * (CW + GAP), y, d }); run.free[d] = y + CH + DY;
  }
  const ps = [...pos.values()], y = Math.min(...ps.map((p) => p.y)) - 24;
  return { run, pos, links, box: { x: -20, y, w: Math.max(...ps.map((p) => p.x)) + CW + 40, h: Math.max(...ps.map((p) => p.y)) + CH + 24 - y } };
}
function follow() {              // while it is drawn: the camera stays still, and steps back only when a card would be out of sight
  const b = shown.box, W = canvas.clientWidth - 30, H = canvas.clientHeight - 70, c = RUN.cam;
  if (c && (b.x + b.w) * c.k + c.x <= W && (b.y + b.h) * c.k + c.y <= H) return null;
  const room = c ? 1.15 : 1, k = Math.max(ZMIN, Math.min(c ? c.k : 0.9, (W - 30) / (b.w * room), (H - 40) / (b.h * room)));
  return (RUN.cam = { k, x: 30 - b.x * k, y: 40 - b.y * k });
}
function renderFlow(move = true) {
  $("#fnote").textContent = "";
  document.body.classList.toggle("ov", !current);
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === (current ? "api" : "overview")));
  if (!current || !RUN) { settle(); shown = null; world.querySelectorAll(".card").forEach((c) => c.remove()); els.clear(); svg.innerHTML = ""; if (!current) renderOverview(); return; }
  const before = shown?.run === RUN;
  const wide = shown?.width;
  shown = layout(); shown.width = canvas.clientWidth;
  for (const [id, el] of els) if (!shown.pos.has(id)) { els.delete(id); if (before) { el.classList.add("out"); setTimeout(() => el.remove(), 180); } else el.remove(); }
  for (const id of shown.pos.keys()) {          // a card is replaced only when what it shows has changed
    const html = card(id), el = els.get(id);
    if (el?.html === html) continue;
    const t = document.createElement("template"); t.innerHTML = html; const c = t.content.firstElementChild; c.html = html;
    if (el) el.replaceWith(c); else { c.classList.add("in"); world.append(c); }
    els.set(id, c);
  }
  light();
  drawAt(shown.pos);
  if (!before) { if (motion) { cancelAnimationFrame(motion.raf); motion = null; } view = RUN.done || RUN.nodes.size > 1 ? camera() : follow(); RUN.cam ||= view; apply(); }
  else if (!RUN.done) { const to = !RUN.held && follow(); if (to) moveTo(to); }
  else if (!RUN.fit || wide !== shown.width) { if (RUN.fit || !RUN.held) moveTo(camera()); RUN.fit = true; }      // drawn: the whole graph
  else if (move) moveTo(keepInView());
}
world.addEventListener("mouseover", (e) => { const c = e.target.closest(".card[data-id]"); if (c && !drag && !c.contains(e.relatedTarget)) pulse(c); });
world.addEventListener("click", (e) => { const c = e.target.closest(".card[data-id]"); if (!c || !N[c.dataset.id]) return;
  if (!N[c.dataset.id].entry) document.body.classList.add("side-open");                 // opened first, so the camera knows the space left
  lit = true; select(c.dataset.id); pulse(); });
// ------------------------------------------------------------------ overview: dashboard
const OSTAT = (c) => ({ 2: "#22c55e", 3: "#3b82f6", 4: "#f97316", 5: "#ef4444" })[String(c)[0]] || "#a1a1aa";      // the status colours, stronger: the overview is read at a glance
// what someone opening openhood wants first, on one screen: is it healthy, where does it fail, what does it reach outside, what is new
const OV = { raw: "", data: null, timer: 0 };
const dayTime = (us) => { const [t, day] = at2(us); return day === "Today" ? t : `${day}, ${t.slice(0, 5)}`; };
const ago = (us) => { const s = Math.max(0, (Date.now() - us / 1000) / 1000); return s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : `${Math.floor(s / 86400)} d ago`; };
const otag = (t, c) => `<span class="tag" style="--c:${c}">${esc(t)}</span>`;
const routeKey = (r) => `${r.method} ${r.path}`;
function spark(values, c) {      // a line the size of a word: how a count went over the period of the runs
  if (values.length < 2 || !values.some(Boolean)) return `<div class="ospark"></div>`;
  const hi = Math.max(...values), at = (v, i) => `${(i / (values.length - 1)) * 100},${22 - (v / hi) * 20}`;
  const line = values.map(at).join(" "), id = `g${c.slice(1)}`;
  return `<svg class="ospark" viewBox="0 0 100 24" preserveAspectRatio="none"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c}" stop-opacity=".45"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs>`
    + `<polygon points="0,24 ${line} 100,24" fill="url(#${id})"/><polyline points="${line}" style="stroke:${c}"/></svg>`;
}
function buckets(points, n = 28) {
  if (!points.length) return [[], []];
  const a = points[0][2], b = points.at(-1)[2], w = Math.max(1, (b - a) / n), runs = new Array(n).fill(0), bad = new Array(n).fill(0);
  for (const p of points) { const i = Math.min(n - 1, Math.floor((p[2] - a) / w)); runs[i]++; bad[i] += p[4]; }
  return [runs, bad];
}
function strip(list, lo, hi) {   // a route's last runs, one tick each: its height is how long it took, red when it failed
  if (!list.length) return "";
  const h = (d) => (hi > lo ? 3 + (Math.log(Math.max(d, 1)) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) * 15 : 10);
  return `<svg class="ostrip" viewBox="0 0 ${list.length * 4} 18" preserveAspectRatio="xMaxYMid meet">${list.map(([d, f], i) => `<rect x="${i * 4}" y="${18 - h(d)}" width="2.5" height="${h(d)}" rx="1" class="${f ? "f" : ""}"/>`).join("")}</svg>`;
}
async function renderOverview() {
  const raw = await fetch("/api/overview").then((x) => (x.ok ? x.text() : "")).catch(() => "");
  if (raw === OV.raw && $("#overview .ofit")) return; OV.raw = raw;
  const d = OV.data = raw ? JSON.parse(raw) : null, app = APP || { name: G.name, routes: API.routes.map((r) => ({ ...r, path: r.full_path })) }, R = app.routes, fmt = (n) => n.toLocaleString();
  const ran = new Map((d?.routes || []).map((r) => [routeKey(r), r])), hit = R.filter((r) => ran.has(routeKey(r))).length, pts = d?.points || [];
  const say = [app.summary, app.description].filter(Boolean).join(" · ").replace(/\s+/g, " ");
  const head = `<div class="ohead"><h2>${esc(app.name)}</h2>${app.version ? `<em>${esc(app.version)}</em>` : ""}${say ? `<span>${esc(say)}</span>` : ""}</div>`;
  const w = d?.warnings || {}, warns = [[w.dropped?.length, "runs stopped being followed after 5,000 function calls"], [w.untraced?.length, "runs came in before the code was read: their functions were not followed"],
    [d?.lost, `runs could not be saved${d?.failed ? `: ${esc(d.failed)}` : ""}`]].filter(([n]) => n);
  const warn = warns.length ? `<details class="owarn"><summary>${warns.length} warning${warns.length > 1 ? "s" : ""}</summary>${warns.map(([n, t]) => `<div><b>${fmt(n)}</b> ${t}</div>`).join("")}</details>` : "";
  // the numbers
  const [perRun, perBad] = buckets(pts), ext = d?.external || [], calls = ext.reduce((s, x) => s + x.times, 0), total = d?.total || 0, failed = d?.failed_total || 0;
  const tile = (label, value, line = "", cls = "", tag = "") => `<div class="okpi ${cls}"><span class="ol">${label}${tag}</span><b>${value}</b>${line}</div>`;      // the number alone; the two lines only for their colour and shape
  const kpis = `<div class="okpis">
    ${tile("Runs", fmt(total), spark(perRun, "#3b82f6"))}
    ${tile("Failed", fmt(failed), spark(perBad, "#ef4444"), failed ? "bad" : "")}
    ${tile("Routes run", `${fmt(hit)}<i> of ${fmt(R.length)}</i>`)}
    ${tile("Median time", d?.median_us != null ? ms(d.median_us / 1000) : "–")}
    ${tile("External", fmt(ext.length))}
    ${tile("Last run", d?.last ? ago(d.last) : "–", "", "", d?.last_status ? otag(d.last_status, OSTAT(d.last_status)) : "")}</div>`;



  // A. routes: failing first
  const all = pts.filter((p) => p[3] > 0).map((p) => p[3]), lo = Math.min(...all, 1e9), hi = Math.max(...all, 1), byRoute = new Map();
  for (const p of pts) (byRoute.get(p[1]) || byRoute.set(p[1], []).get(p[1])).push([p[3], p[4]]);
  const rows = R.map((r) => ({ r, x: ran.get(routeKey(r)) })).sort((p, q) => (q.x?.failed || 0) - (p.x?.failed || 0) || (q.x?.runs ?? -1) - (p.x?.runs ?? -1));
  const routes = rows.map(({ r, x }) => `<div class="ort${x ? "" : " never"}"><div class="two">${otag(r.method, MCOLOR[r.method] || "#a1a1aa")}<b>${esc(r.path)}</b></div>
    ${x ? `<span class="n">${fmt(x.runs)}</span><span class="n${x.failed ? " fail" : " zero"}">${fmt(x.failed)}</span><div class="os">${strip((byRoute.get(x.id) || []).slice(-36), lo, hi)}</div><span class="n">${ms(x.median_us / 1000)}</span>
      <span class="lt">${x.last_status ? otag(x.last_status, OSTAT(x.last_status)) : ""}${esc(ago(x.last_at))}</span>` : `<span class="n zero">0</span><span></span><span></span><span></span><span class="lt zero">Never run</span>`}<span></span>
    <div class="ogo"><button data-oapi="${esc(routeKey(r))}">API</button>${x ? `<button data-omap="${esc(routeKey(r))}">Map</button><button data-oruns="${x.id}">Runs</button>` : ""}</div></div>`).join("");
  // B. errors: status codes and errors that left the app, by count
  const errs = []; for (const f of d?.failing || []) { for (const [st, n] of f.statuses) errs.push({ label: String(st), status: st, n, route: `${f.method} ${f.path}`, id: f.route_id });
    for (const e of f.errors) errs.push({ label: e.exception.split(".").pop() + (e.code ? ` ${e.code}` : ""), n: e.n, route: `${f.method} ${f.path}`, id: f.route_id }); }
  errs.sort((p, q) => q.n - p.n); const emax = Math.max(1, ...errs.map((e) => e.n));
  const bar = (n, max, c) => `<div class="obar"><i style="width:${(100 * n) / max}%;--c:${c}"></i></div>`;
  const errorRows = errs.slice(0, 6).map((e) => `<div class="obl" data-ofail="${e.id}"><div class="lbl">${typeof e.status === "number" ? otag(e.label, OSTAT(e.status)) : `<b class="ec">${esc(e.label)}</b>`}<small>${esc(e.route)}</small></div>${bar(e.n, emax, typeof e.status === "number" ? OSTAT(e.status) : "#ef4444")}<span class="n">${fmt(e.n)}</span></div>`).join("");
  // C. outside
  const xmax = Math.max(1, ...ext.map((x) => x.times));
  const extRows = ext.slice(0, 6).map((x) => `<div class="obl" data-oext="1" title="${esc(`Functions: ${x.functions.map(shortFn).join(", ")}\nRoutes: ${x.routes.map((r) => `${r.method} ${r.path}`).join(", ")}`)}"><div class="lbl">${otag(place(x), "#f59e0b")}<small>in ${fmt(x.runs)} run${x.runs === 1 ? "" : "s"}</small></div>${bar(x.times, xmax, "#f59e0b")}<span class="n">${fmt(x.times)}</span></div>`).join("");
  // E. new
  const facts = (d?.new || []).slice(0, 8).flatMap((f) => learned({ run: { method: f.method, route: f.route }, new: [f] }).flatMap((x) => x.list.map(([n, t]) =>
    `<div class="onf" data-onew="${f.route_id || 0}:${f.first_run_id || 0}"><b>${esc(x.who)}</b><div><span style="--c:${x.c}">${x.verb}</span> ${n ? `<code>${esc(n)}</code> ` : ""}<em>${esc(t)}</em></div><small>${esc(ago(f.first_seen_at))}</small></div>`))).slice(0, 8).join("");
  const card = (cls, title, n, link, body, empty) => `<section class="ocard ${cls}"><header><h4>${title}${n == null ? "" : `<span>${fmt(n)}</span>`}</h4>${link || ""}</header><div class="ob">${body || `<div class="inone">${empty}</div>`}</div></section>`;
  const more = (only, t) => `<button class="omore" data-oonly="${only}">${t}</button>`;
  const at = [...document.querySelectorAll("#overview .ob")].map((x) => x.scrollTop), told = $("#overview .owarn")?.open;
  $("#overview").innerHTML = `<div class="ofit">${head}${warn}${kpis}<div class="omain">
    ${card("oa", "Routes", R.length, "", `<div class="ort oh"><span>Route</span><span class="n">Runs</span><span class="n">Failed</span><span class="n">Last runs</span><span class="n">Median</span><span class="lt">Last run</span><span></span><span></span></div>${routes}`, "No routes.")}
    ${card("ob1", "Errors", errs.length, errs.length ? more("errors", "All") : "", errorRows, "No failing runs.")}
    ${card("oc", "External", ext.length, ext.length ? more("external", "All") : "", extRows, "No external calls.")}
    ${card("od", "Run times", pts.length, `<span class="olegend"><i></i>ran <i class="f"></i>failed</span>`, pts.length ? `<div class="oscatter"></div>` : "", "No runs.")}
    ${card("oe", "New", null, facts ? more("new", "All") : "", facts, "Nothing new.")}</div></div>`;
  document.querySelectorAll("#overview .ob").forEach((x, i) => { x.scrollTop = at[i] || 0; }); if (told && $("#overview .owarn")) $("#overview .owarn").open = true;
  drawTimes();
}
function drawTimes() {           // every run: when it came (across), how long it took (up, by tens); wheel or buttons zoom in time, a drag moves, a click opens the run
  const el = $("#overview .oscatter"), pts = OV.data?.points || []; if (!el || !pts.length) return;
  const W = el.clientWidth, H = el.clientHeight, L = 58, B = 28, T = 14, Rr = 16; if (W < 50 || H < 50) return;
  const a0 = pts[0][2], a1 = Math.max(pts.at(-1)[2], a0 + 1), pad = (a1 - a0) * 0.02, all = [a0 - pad, a1 + pad];
  const [t0, t1] = OV.view || all; OV.all = all;
  const ds = pts.map((p) => Math.max(p[3], 1)), y0 = Math.floor(Math.log10(Math.min(...ds))), y1 = Math.max(y0 + 1, Math.ceil(Math.log10(Math.max(...ds))));
  const X = (t) => L + ((t - t0) / (t1 - t0)) * (W - L - Rr), Y = (dd) => T + (1 - (Math.log10(Math.max(dd, 1)) - y0) / (y1 - y0)) * (H - T - B);
  OV.X = { L, R: W - Rr, t0, t1 };
  let g = `<rect x="${L}" y="${T}" width="${W - L - Rr}" height="${H - T - B}" class="pa"/>`;
  for (let e = y0; e <= y1; e++) { const y = Y(10 ** e); g += `<line x1="${L}" x2="${W - Rr}" y1="${y}" y2="${y}" class="gl"/><text x="${L - 10}" y="${y + 3.5}" text-anchor="end">${ms(10 ** e / 1000)}</text>`; }
  const n = Math.max(2, Math.min(6, Math.floor((W - L - Rr) / 150)));
  for (let k = 0; k <= n; k++) { const t = t0 + ((t1 - t0) * k) / n, x = X(t);
    g += `<line x1="${x}" x2="${x}" y1="${T}" y2="${H - B}" class="gl v"/><text x="${x}" y="${H - 9}" text-anchor="${k === 0 ? "start" : k === n ? "end" : "middle"}">${esc(dayTime(t))}</text>`; }
  const shown = pts.filter((p) => p[2] >= t0 && p[2] <= t1);
  const dots = shown.map((p) => `<circle cx="${X(p[2]).toFixed(1)}" cy="${Y(p[3]).toFixed(1)}" r="4" class="${p[4] ? "f" : ""}" data-orun="${p[0]}" data-tip="${esc(`${dayTime(p[2])} · ${ms(p[3] / 1000)}${p[5] ? ` · ${p[5]}` : ""}`)}"/>`).join("");
  el.innerHTML = `<svg width="${W}" height="${H}"><defs><clipPath id="oclip"><rect x="${L}" y="0" width="${W - L - Rr}" height="${H}"/></clipPath></defs>${g}<g clip-path="url(#oclip)">${dots}</g></svg>`
    + `<div class="otip"></div>${XCTL.replace(/data-xz/g, "data-oz")}`;
}
function zoomTimes(f, x) {       // around the time under x; never past the runs on either side
  const [a, b] = OV.view || OV.all, w = OV.X.R - OV.X.L, at = a + ((x ?? OV.X.L + w / 2) - OV.X.L) / w * (b - a), span = Math.min(OV.all[1] - OV.all[0], Math.max(2e6, (b - a) * f));
  let lo = at - (at - a) * (span / (b - a)); lo = Math.max(OV.all[0], Math.min(lo, OV.all[1] - span));
  OV.view = span >= OV.all[1] - OV.all[0] ? null : [lo, lo + span]; drawTimes();
}
$("#overview").addEventListener("wheel", (e) => { const el = e.target.closest?.(".oscatter"); if (!el) return; e.preventDefault();
  zoomTimes(Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.002)), e.clientX - el.getBoundingClientRect().left); }, { passive: false });
let opull = null;
$("#overview").addEventListener("pointerdown", (e) => { const el = e.target.closest(".oscatter"); if (!el || e.button || e.target.closest(".xctl") || !OV.view) return;
  opull = { x: e.clientX, view: [...OV.view], moved: false }; el.setPointerCapture(e.pointerId); });
$("#overview").addEventListener("pointermove", (e) => {
  const el = e.target.closest?.(".oscatter"), tip = el?.querySelector(".otip"), c = e.target.closest?.("circle[data-tip]");
  if (tip) { tip.classList.toggle("on", !!c && !opull); if (c) { const b = el.getBoundingClientRect(), d = c.getBoundingClientRect(); tip.textContent = c.dataset.tip;
    tip.style.left = `${Math.min(b.width - tip.offsetWidth - 8, Math.max(8, d.left - b.left + d.width / 2 - tip.offsetWidth / 2))}px`; tip.style.top = `${d.top - b.top - tip.offsetHeight - 8}px`; } }
  if (!opull) return; const dx = e.clientX - opull.x; if (Math.abs(dx) > 3) opull.moved = true;
  const [a, b] = opull.view, dt = (-dx / (OV.X.R - OV.X.L)) * (b - a), lo = Math.max(OV.all[0], Math.min(a + dt, OV.all[1] - (b - a)));
  OV.view = [lo, lo + (b - a)]; el?.classList.add("dragging"); drawTimes();
});
addEventListener("pointerup", () => { if (opull) setTimeout(() => { opull = null; }, 0); $("#overview .oscatter")?.classList.remove("dragging"); });
addEventListener("resize", () => { if (document.body.classList.contains("ov") && !current) drawTimes(); });
// from the overview to the page that has the details
async function goRuns(only = "", route = 0, open = 0, step = null) {      // step: the call of the run to show
  Object.assign(LOG, { only, route }); LOG.open.clear(); LOG.pick = null;
  if (open) { LOG.full[open] ||= await fetch(`/api/saved?id=${open}`).then((x) => (x.ok ? x.json() : null)); if (LOG.full[open]) LOG.open.add(open); }
  if (step != null && LOG.full[open]) { const run = savedRun(LOG.full[open]), all = stepsOf(run.steps[step]?.node, run).map((s) => s.id); if (all.includes(step)) { LOG.tab[open] = "graph"; LOG.pick = { run: open, steps: all, nth: all.indexOf(step) }; } }
  await showRuns(); if (!open) return;
  if (!$(`#runs [data-run-id="${open}"]`)) {      // older than the first page: the list starts at it
    const x = await fetch(logUrl(`&before=${open + 1}`)).then((r) => r.json()); Object.assign(LOG, { runs: x.runs, more: x.runs.length === 100 }); renderRuns(); }
  $(`#runs [data-run-id="${open}"]`)?.scrollIntoView({ block: "start" });
}
$("#overview").addEventListener("click", (e) => {
  const t = (k) => e.target.closest(`[data-${k}]`)?.dataset[k];
  if (t("oapi")) { apiMode = true; return openRoute(API.routes.find((r) => `${r.method} ${r.full_path}` === t("oapi")).id); }
  if (t("omap")) { MAP.from = apiRoute; Object.assign(MAP, { route: t("omap"), pick: null }); return showMap(); }
  if (t("oruns")) return goRuns("", +t("oruns"));
  if (t("ofail")) return goRuns("errors", +t("ofail"));
  if (t("oext")) return goRuns("external");
  if (t("oonly")) return goRuns(t("oonly"));
  const oz = e.target.closest("[data-oz]"); if (oz) return oz.dataset.oz === "fit" ? (OV.view = null, drawTimes()) : zoomTimes(oz.dataset.oz === "in" ? 1 / 1.4 : 1.4);
  if (t("orun")) { if (opull?.moved) return; return goRuns("", 0, +t("orun")); }
  if (t("onew")) { const [route, run] = t("onew").split(":").map(Number); return goRuns("", route, run); }
});
function showOverview() {
  current = null; apiMode = false;
  document.body.classList.remove("api"); renderFlow();
  closeSide(); keepOverview();
}
function keepOverview() {
  clearInterval(OV.timer);
  OV.timer = setInterval(() => { if (current || !document.body.classList.contains("ov") || document.body.classList.contains("rv") || document.body.classList.contains("mv")) return clearInterval(OV.timer); if (!document.hidden) renderOverview(); }, 3000);
}
// ------------------------------------------------------------------ the project model: files and the scopes written in them
let M = null;
const DEFS = new Set(["FunctionDef", "AsyncFunctionDef", "ClassDef"]);
const FUNCS = new Set(["FunctionDef", "AsyncFunctionDef"]);
function prepModel(raw) {
  const S = raw.scopes, kidScopes = {}, defOf = {};
  for (const sc of Object.values(S)) if (sc.parent) (kidScopes[sc.parent] ||= []).push(sc.id);
  for (const sc of Object.values(S)) if (sc.parent && DEFS.has(sc.kind)) defOf[sc.parent + ":" + sc.name] ??= sc.id;
  const fileOfMod = Object.fromEntries(raw.files.map((f) => [f.module, f.file]));
  const desc = (sid) => { const out = [sid]; for (let i = 0; i < out.length; i++) out.push(...(kidScopes[out[i]] || [])); return out; };
  return { ...raw, S, kidScopes, defOf, fileOfMod, desc };
}

let FACTS = null;                // what reading the code says about each function

// ------------------------------------------------------------------ API: FastAPI routes, each opening its call graph
let API = null;
const MCOLOR = { GET: "#22c55e", POST: "#3b82f6", PUT: "#f59e0b", PATCH: "#f59e0b", DELETE: "#ef4444", WEBSOCKET: "#a855f7" };
// the routes come from the running app. `old`, what the code says, only links them to the functions of the graph
function fromApp(old) {
  const was = new Map(old.routes.map((r) => [`${r.method} ${r.full_path}`, r]));
  const routes = APP.routes.map((r) => {
    const o = was.get(routeKey(r)), body = r.parameters.filter((p) => p.in === "body");
    return { method: r.method, full_path: r.path, file: r.file, line: r.line, fn: r.function, served: true, handler: o?.handler, depends_on: o?.depends_on || [],
      docs: { summary: r.summary || "", description: r.description || "", tags: r.tags, deprecated: r.deprecated, in_schema: r.in_schema, extra: r.openapi_extra, security: [], responses: [],
        parameters: r.parameters.filter((p) => p.in !== "body"), body: body.length ? { media_type: (body.find((p) => /multipart/.test(p.media_type)) || body[0]).media_type } : null } };
  });
  return { ...old, routes, routers: [{ about: { openapi_tags: APP.tags } }] };
}
async function loadApi() {
  if (!API) {
    const [r, m] = await Promise.all([fetch("/api/routes").then((x) => x.json()), M ? null : fetch("/api/model").then((x) => x.json())]);
    if (m) M = prepModel(m);
    API = APP ? fromApp(r) : r;
    const byPos = {};
    for (const n of G.nodes) if (n.file && n.line) byPos[`${n.file}:${n.line}:${n.name}`] = n.id;
    API.routes.forEach((rt, i) => {                // a route is a starting point of the call graph, like a command
      const sc = rt.handler && M.S[rt.handler], gid = sc && byPos[`${sc.file}:${sc.line}:${sc.name}`];
      rt.gid = gid; rt.id = "route:" + i; rt.fn ??= sc?.name;
      N[rt.id] = { id: rt.id, kind: "run", entry: true, name: `${rt.method} ${rt.full_path}`, file: rt.file, line: rt.line };
      const deps = [...new Set(rt.depends_on.flatMap((d) => d.ids))].map(gidOf).filter(Boolean).map(toItem).filter(Boolean);      // run before the handler
      OUTI[rt.id] = [...deps.map((b) => ({ a: rt.id, b, kind: "depends", sure: true, line: 0, args: [], text: "" })),
        ...(gid ? [{ a: rt.id, b: gid, kind: "registers", sure: true, line: 0, args: [], text: "" }] : [])];
      for (const l of OUTI[rt.id]) (INI[l.b] ||= []).push(l);
    });
    for (const [sid, list] of Object.entries(API.sub_dependencies)) {      // a dependency and those it declares itself
      const a = toItem(gidOf(sid)); if (!a) continue;
      for (const b of list.map(gidOf).map(toItem)) if (b && !(OUTI[a] || []).some((l) => l.b === b)) {
        const l = { a, b, kind: "depends", sure: true, line: 0, args: [], text: "" }; (OUTI[a] ||= []).unshift(l); (INI[b] ||= []).push(l); }
    }
  }
}
async function showApi() {
  const here = !document.body.classList.contains("ov");
  document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  await loadApi();
  apiMode = true; current = "api"; lit = false; closeSide();
  setBig(here || !RUN); renderTree(); renderFlow();      // pressed again: back to the big card
}
async function openRoute(id) {
  await loadApi(); document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  apiMode = true; current = "api"; lit = false; apiRoute = id; closeSide();
  setBig(RUN?.route !== id); renderTree(); renderFlow();
}
const playBtn = (r) => `<button type="button" class="play" data-run="${esc(r.id)}"><svg viewBox="0 0 24 24"><path class="a" d="M8 5.5v13l11-6.5z"/><path class="b" d="M7 7h10v10H7z"/></svg></button>`;
function groupsOf(list) {
  // grouped by first tag, in the order the app declares them; no headings when nothing is tagged
  const declared = (API?.routers || []).flatMap((o) => (Array.isArray(o.about?.openapi_tags) ? o.about.openapi_tags : []));
  const groups = new Map(declared.map((t) => [t.name, []])), says = new Map(declared.map((t) => [t.name, t.description]));
  for (const r of list) { const t = r.docs.tags[0] || ""; (groups.get(t) || groups.set(t, []).get(t)).push(r); }
  return { says, shownGroups: [...groups].filter(([, l]) => l.length).sort(([a], [b]) => !a - !b) };
}
function grouped(list, row) {
  const { says, shownGroups } = groupsOf(list), tagged = (API?.routes || []).some((r) => r.docs.tags.length);
  return shownGroups.map(([t, l]) => (tagged ? `<div class="rg">${esc(t || "No tag")}${says.get(t) ? `<em>${esc(says.get(t))}</em>` : ""}<span>${l.length}</span></div>` : "") + l.map(row).join("")).join("") || `<div class="xnote">Nothing matches.</div>`;
}
// the title someone wrote; without one, FastAPI makes it from the function's name, which says nothing more
const titleOfRoute = (r) => { const t = r.docs.summary || ""; return r.fn && t.toLowerCase() === r.fn.replace(/_/g, " ").toLowerCase() ? "" : t; };
function renderRoutes() {
  const q = $("#search").value.trim().toLowerCase();
  const list = (API?.routes || []).filter((r) => !q || `${r.method} ${r.full_path} ${r.file} ${r.docs.tags.join(" ")} ${r.docs.summary}`.toLowerCase().includes(q));
  const bar = (r) => {
    const open = r.id === apiRoute;
    return `<section class="rcard${open ? " ropen" : ""}${r.docs.deprecated ? " dep" : ""}" style="--c:${MCOLOR[r.method] || "#a1a1aa"}"><div class="rr${open ? " sel" : ""}" data-route="${esc(r.id)}"><span class="mth">${esc(r.method)}</span>`
      + `<span class="rp"><b>${esc(r.full_path || "?")}</b><span class="sum">${esc(titleOfRoute(r) || r.docs.description.trim().split("\n")[0])}</span><span class="src">${r.fn ? esc(r.fn) + "() · " : ""}${esc(r.file.split("/").pop())}</span></span><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></div>${open ? `<div class="rbody">${sideRoute(N[r.id])}</div>` : ""}</section>`;
  };
  const models = Object.entries(LIVE.openapi?.components?.schemas || {}).filter(([k]) => !q || k.toLowerCase().includes(q));
  $("#tree").innerHTML = grouped(list, bar) + (models.length ? `<div class="schemas bo"><div class="rg">Schemas<span>${models.length}</span></div>${models.map(([k, x]) => `<details class="sf"><summary class="sr"><b>${esc(k)}</b><span>${esc(typeOf(x))}</span><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></summary><div class="kids" data-refs="${esc(JSON.stringify([`#/components/schemas/${k.replace(/~/g, "~0").replace(/\//g, "~1")}`]))}"></div></details>`).join("")}</div>` : "");
  playButtons();
}
$("#topbar .tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-view]"); if (!b) return;
  if (e.target.closest("[data-cclose]")) { b.hidden = true; CMP.d = []; CMP.picks = [null, null]; if (!b.classList.contains("on")) return; document.body.classList.remove("cv"); return showRuns(); }
  if (b.dataset.view === "compare") return showCompare();
  document.body.classList.remove("rv", "mv", "cv");
  if (b.dataset.view === "runs") return showRuns();
  if (b.dataset.view === "map") return showMap();
  b.dataset.view === "overview" ? showOverview() : showApi();
});

function select(id) {
  if (!N[id]) return;
  current = id; document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  if (N[id].entry) { if (apiRoute !== id) { apiRoute = id; renderTree(); } } else openSide(id);
  renderFlow();
}

// ------------------------------------------------------------------ details panel
const PY_KW = new Set("False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case".split(" "));
const PY_BI = new Set("print len range str int float bool dict list set tuple type isinstance super open enumerate zip map filter sorted min max sum any all getattr setattr hasattr object Exception self cls".split(" "));
function highlightPy(src) {
  const re = /("""[\s\S]*?"""|'''[\s\S]*?'''|[rbfuRBFU]{0,2}"(?:\\.|[^"\\\n])*"|[rbfuRBFU]{0,2}'(?:\\.|[^'\\\n])*')|(#[^\n]*)|(@[\w.]+)|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_]\w*)\b/g;
  let out = "", last = 0, m;
  while ((m = re.exec(src))) {
    out += esc(src.slice(last, m.index)); last = re.lastIndex;
    const [t, str, com, dec, num, word] = m;
    out += str ? `<span class="tk-s">${esc(t)}</span>` : com ? `<span class="tk-c">${esc(t)}</span>` : dec ? `<span class="tk-d">${esc(t)}</span>`
      : num ? `<span class="tk-n">${esc(t)}</span>` : PY_KW.has(word) ? `<span class="tk-k">${esc(t)}</span>` : PY_BI.has(word) ? `<span class="tk-b">${esc(t)}</span>` : esc(t);
  }
  out += esc(src.slice(last));
  const lines = [], openSpans = [];
  for (const line of out.split("\n")) {
    let l = openSpans.map((c) => `<span class="${c}">`).join("") + line;
    for (const mm of line.matchAll(/<span class="([^"]+)">|<\/span>/g)) mm[1] ? openSpans.push(mm[1]) : openSpans.pop();
    l += "</span>".repeat(openSpans.length);
    lines.push(`<span class="l">${l || " "}</span>`);
  }
  return lines.join("");
}
function docSection(raw) {
  const txt = String(raw || "").trim();
  if (!txt) return "";
  const cut = txt.search(/\n\s*\n/), head = cut < 0 ? txt : txt.slice(0, cut), rest = cut < 0 ? "" : txt.slice(cut).trim();
  const ticks = (t) => esc(t).replace(/`{1,2}([^`\n]+)`{1,2}/g, "<code>$1</code>");
  return `<h3>What it does</h3><div class="docbox"><div class="dh"><div class="sum">${ticks(head.replace(/\s*\n\s*/g, " "))}</div>${rest ? `<button class="more" onclick="this.closest('.docbox').classList.toggle('open')">More</button>` : ""}</div>${rest ? `<div class="rest">${ticks(rest)}</div>` : ""}</div>`;
}
const SRC = {};
const codeBox = (file, line, src) => (src.trim() ? `<h3>Code <span class="h3n">${esc(file)}:${line}</span></h3><pre class="code" style="--start:${line - 1}">${highlightPy(src.replace(/\s+$/, ""))}</pre>` : "");
async function codeSection(n) {
  if (!n.file) return "";
  if (n.observed) {              // a function that ran: its code, from its file
    const c = await fetch(`/api/code?file=${encodeURIComponent(n.file)}&name=${encodeURIComponent(n.full)}&line=${n.first}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!c) return "";
    n.line = n.first + c.skipped; n.end_line = n.line + c.code.split("\n").length - 1; return codeBox(n.file, n.line, c.code);
  }
  SRC[n.file] ||= fetch(`/api/source?file=${encodeURIComponent(n.file)}`).then((r) => (r.ok ? r.text() : ""));
  const lines = (await SRC[n.file]).split("\n");
  const a = n.kind === "module" ? 1 : n.line, b = n.kind === "module" ? Math.min(lines.length, 400) : (n.end_line || n.line);
  return codeBox(n.file, a, lines.slice(a - 1, b).join("\n"));
}
// the panel of a graph node: what the code says it does, then the code
const STD = new Set(G.nodes.filter((n) => n.kind === "external" && n.stdlib).map((n) => n.package));
let GID = null;                  // scope id -> graph node
const gidOf = (sid) => { if (!GID) { GID = {}; const at = {}; for (const n of G.nodes) if (n.file && n.line) at[`${n.file}:${n.line}:${n.name}`] = n.id;
  for (const sc of Object.values(M.S)) GID[sc.id] = at[`${sc.file}:${sc.line}:${sc.name}`]; } return GID[sid]; };
const sidOf = (n) => Object.values(M.S).find((sc) => sc.file === n.file && sc.line === n.line && sc.name === n.name)?.id;
const titleOf = (n) => (FN(n) ? `${n.kind === "method" ? (n.full || n.id).split(".").slice(-2).join(".") : n.name}()` : n.kind === "module" ? n.file.split("/").pop() : n.name);
const block = (title, rows) => (rows.length ? `<h3>${title} <span class="h3n">${rows.length}</span></h3><div class="tbl">${rows.join("")}</div>` : "");
const linkRow = (n, meta = "") => `<div class="tr go" data-go="${esc(n.id)}"><span class="who" style="--c:${n.entry ? "#f472b6" : colorOf(n)}"><i></i><code>${esc(titleOf(n))}</code>${n.file ? `<span class="mod">${esc(n.file)}</span>` : ""}</span><span class="meta">${esc(meta)}</span></div>`;
const textRow = (a, b = "", meta = "") => `<div class="tr"><span class="txt"><code>${esc(a)}</code>${b ? `<span>${esc(b)}</span>` : ""}</span><span class="meta">${esc(meta)}</span></div>`;
const linesOf = (a) => (a.length > 3 ? `lines ${a.slice(0, 3).join(", ")}…` : `line${a.length > 1 ? "s" : ""} ${a.join(", ")}`);
function sideFunction(n) {
  const f = FACTS.functions[sidOf(n)]; if (!f) return "";
  const own = new Map(), lib = new Map();
  const put = (m, k, c) => (m.get(k) || m.set(k, []).get(k)).push(c.line);
  for (const c of f.calls) {
    const t = c.target;
    if (["function", "method", "class"].includes(t.kind)) { const g = gidOf(t.id); if (g) put(own, g, c); }
    else if (t.kind === "library" && !STD.has(t.package)) put(lib, t.id, c);
  }
  const uniq = (a) => [...new Set(a)];
  // what the code alone does not say: found in the objects of the started app, or seen in a run
  const more = (OUTI[n.id] || []).filter((l) => !own.has(l.b) && ["in_memory", "wrapped_by"].includes(l.kind))
    .map((l) => linkRow(N[l.b], l.kind === "wrapped_by" ? "decorator · memory" : `${linesOf(uniq(l.lines))} · memory`));
  const HOW = { passes: "hands it over", returns: "returns it", library_runs: "may run it", registers: "route", depends: "depends on it", overridden_by: "base method", implicit: "implicit", in_memory: "calls it · memory", wrapped_by: "decorated by it" };
  const callers = (INI[n.id] || []).filter((l) => N[l.a]);
  const needs = (OUTI[n.id] || []).filter((l) => l.kind === "depends");
  return block("Depends on", needs.map((l) => linkRow(N[l.b]))) + block("Takes", f.params.map((x) => textRow((x.kind === "*args" ? "*" : x.kind === "**kwargs" ? "**" : "") + x.name, x.annotation || "", x.default ? `= ${x.default}` : "")))
    + block("Calls", [...[...own].map(([g, l]) => linkRow(N[g], linesOf(uniq(l)))), ...more])
    + block("Library calls", [...lib].map(([t, l]) => textRow(t, "", linesOf(uniq(l)))))
    + block(f.is_generator ? "Yields and returns" : "Returns", f.returns.filter((x) => x.value).map((x) => textRow(x.value, "", `line ${x.line}`)))
    + block("Raises", f.raises.map((x) => textRow(x.value || "re-raise", "", `line ${x.line}`)))
    + block("Used by", callers.map((l) => linkRow(N[l.a], HOW[l.kind] || "calls it")));
}
// what Swagger says about a route: FastAPI's own rules, applied to the code
const LIMIT = { gt: ">", ge: "≥", lt: "<", le: "≤", multiple_of: "multiple of", min_length: "min length", max_length: "max length", pattern: "pattern", max_digits: "max digits", decimal_places: "decimals" };
const oneLine = (v) => (typeof v === "string" ? v : JSON.stringify(v));
// one line per field: name, type = default; its notes below. A model named in a type opens its own panel
const typeHtml = (type, refs) => (refs || []).filter((id) => API.models[id]).reduce((h, id) => { const nm = API.models[id].name;
  return h.replace(new RegExp(`(?<![\\w>"])${nm}(?!\\w)`, "g"), `<a data-model="${esc(id)}">${nm}</a>`); }, esc(type));
const row = (name, type, format = "", notes = [], cls = "") => `<div class="fr ${cls}"><b>${name}</b><span>${type}</span><small>${esc(format)}</small>${notes.filter(Boolean).map((t) => `<div class="nt">${esc(t)}</div>`).join("")}</div>`;
// where: path, query, json... for what a request carries; a model field shows its default there
function fieldRow(f, where = f.in) {
  const lim = [where && f.default != null ? `default ${f.default}` : "", ...Object.entries(f.limits || {}).map(([k, v]) => `${LIMIT[k] || k} ${v}`), f.examples != null ? `example ${oneLine(f.examples)}` : "",
    f.from && gidOf(f.from) ? `from ${titleOf(N[gidOf(f.from)])}` : "", f.computed ? "computed, in responses only" : f.hidden_out ? "in requests only" : "", f.out_name && f.out_name !== f.name ? `${f.out_name} in responses` : ""].filter(Boolean).join(" · ");
  return row(`${esc(f.name)}${f.required ? "<i>required</i>" : ""}`, typeHtml(f.type, f.refs), where || (f.default != null ? `= ${f.default}` : ""), [lim, f.description], f.deprecated ? "dep" : "");
}
// a long list shows its start, and how many more there are
const capped = (rows, keep = 10) => (rows.length <= keep + 2 ? rows.join("") : `${rows.slice(0, keep).join("")}<div class="rest" hidden>${rows.slice(keep).join("")}</div><button type="button" class="more">Show ${(rows.length - keep).toLocaleString()} more</button>`);
const STATUS = (c) => ({ 2: "#34d399", 3: "#60a5fa", 4: "#fb923c", 5: "#f87171" })[String(c)[0]] || "#a1a1aa";
function sideRoute(n) {
  const r = API.routes.find((x) => x.id === n.id);
  const d = r.docs, body = d.body;
  const scheme = (x) => [x.type === "http" ? x.how : x.type === "apiKey" ? `${x.how}${x.key ? `: ${x.key}` : ""}` : x.how, x.tokenUrl && `token URL ${x.tokenUrl}`, x.authorizationUrl && `authorization URL ${x.authorizationUrl}`, x.openIdConnectUrl,
    x.scopes.length && `scopes ${x.scopes.join(", ")}`, x.description].filter(Boolean).join(" · ");
  const media = (t) => (/[/+]json$/.test(t || "") ? "" : (t || "").replace("x-www-form-urlencoded", "form").replace(/[\w-]+\//g, ""));      // only what is not JSON is worth a word
  const own = (t) => (["Successful Response", "Validation Error"].includes(t) ? "" : t);      // FastAPI's own words for 200 and 422 say nothing more than the number
  const inside = (x, way) => { const m = x.refs?.length === 1 && API.models[x.refs[0]];
    return m && m.kind !== "enum" ? capped(m.fields.filter((f) => !(way === "in" ? f.computed : f.hidden_out)).map((f) => fieldRow(f).replace('class="fr ', 'class="fr sub '))) : ""; };
  const input = capped(d.parameters.map((f) => fieldRow(f)))
    + (!body ? "" : body.fields ? capped(body.fields.map((f) => fieldRow(f, media(body.media_type)))) : row(`body${body.required ? "<i>required</i>" : ""}`, typeHtml(body.type, body.refs), media(body.media_type), [body.description]) + inside(body, "in"))
    + d.security.map((x) => row(esc(x.name), esc(x.type), "security", [scheme(x)])).join("");
  const output = d.responses.map((x) => row(`<em style="--c:${STATUS(x.status)}">${esc(x.status)}</em>${esc(own(x.description))}`, x.type ? typeHtml(x.type, x.refs) : x.media_type ? "—" : "No body", media(x.media_type)) + inside(x, "out")).join("");
  const op = opOf(r), text = op?.description ?? d.description;
  const marks = [d.deprecated ? "deprecated" : "", r.method !== "WEBSOCKET" && !d.in_schema ? "hidden in Swagger" : "", r.served ? "" : "router not included in an app"].filter(Boolean);
  const title = titleOfRoute(r);
  const about = (title ? `<b>${esc(title)}</b>` : "") + (text ? `<p>${esc(text.trim()).replace(/`([^`\n]+)`/g, "<code>$1</code>").replace(/([^\n])\n(?![\n\s*-])/g, "$1 ")}</p>` : "")
    + (marks.length ? `<div class="chips">${marks.map((t) => `<span>${esc(t)}</span>`).join("")}</div>` : "");
  const runs = LIVE.live && r.method !== "WEBSOCKET";
  const part = (name, html) => `<div class="part"><div class="sh">${name}</div>${html}</div>`;
  return (runs ? `<div class="rrun">${runForm(r)}<div id="runout">${runResult(r)}</div></div>` : part("Parameters", input || `<p class="nop">No parameters</p>`))
    + `<div class="rdoc">`
    + (about ? `<div class="rd">${about}</div>` : "") + (op ? part("Responses", responsesOf(op)) : APP ? "" : part("Responses", output || `<p class="nop">No declared response</p>`))
    + (d.extra ? part("OpenAPI extra", `<div class="ex"><pre class="val">${esc(typeof d.extra === "string" ? d.extra : JSON.stringify(d.extra, null, 2))}</pre></div>`) : "") + "</div>";
}
// a model has its own panel: its fields, the routes that read or return it, its code
function sideModel(sid) {
  const m = API.models[sid], uses = (x) => (x?.refs || []).includes(sid) || (x?.fields || []).some((f) => f.refs.includes(sid));
  const routes = API.routes.map((r) => [r, [uses(r.docs.body) || r.docs.parameters.some(uses) ? "input" : "", r.docs.responses.some(uses) ? "output" : ""].filter(Boolean).join(", ")]).filter(([, u]) => u);
  const inside = Object.entries(API.models).filter(([id, x]) => id !== sid && x.fields.some((f) => f.refs.includes(sid)));
  const rows = m.kind === "enum" ? m.values.map((v) => row(esc(oneLine(v)), "")) : m.fields.map((f) => fieldRow(f));
  return docSection(m.doc) + `<div class="io"><section class="iocard model"><h4><i></i>${m.kind === "enum" ? "Values" : "Fields"}</h4>${rows.join("") || `<p class="none">No fields</p>`}</section></div>`
    + block("Routes", routes.map(([r, u]) => linkRow(N[r.id], u)))
    + block("Part of", inside.map(([id, x]) => `<div class="tr go" data-model="${esc(id)}"><span class="who" style="--c:#c084fc"><i></i><code>${esc(x.name)}</code><span class="mod">${esc(x.file)}</span></span><span class="meta"></span></div>`));
}
let panel = null, trail = [], hop = null;      // what the panel shows, what it showed before, and the panel a link is being followed from
async function openModel(sid, back = false) {
  const m = API.models[sid]; if (!m) return;
  if (!back && panel && $("#side").classList.contains("open")) trail.push(panel);
  $("#side").classList.add("open"); document.body.classList.add("side-open");
  const me = panel = { model: sid };
  $("#side .shead").style.setProperty("--c", "#c084fc");
  $("#s-title").textContent = m.name; $("#s-sub").textContent = `${m.kind === "enum" ? "Enum" : "Model"} · ${m.file}:${m.line}`;
  $("#s-back").hidden = !trail.length;
  $("#s-body").innerHTML = sideModel(sid); $("#s-body").scrollTop = 0;
  const g = N[gidOf(sid)], code = g ? await codeSection(g) : "";
  if (panel === me) $("#s-body").insertAdjacentHTML("beforeend", code);
}
function sideLibrary(n) {
  const name = (id) => N[id];
  const links = [...(RUN?.links.values() || [])];
  return block("Called from", links.filter((l) => l.b === n.id).map((l) => linkRow(name(l.a)))) + block("Functions it ran", links.filter((l) => l.a === n.id).map((l) => linkRow(name(l.b))));
}
const closeSide = () => { panel = null; $("#side").classList.remove("open"); document.body.classList.remove("side-open"); };
async function openSide(id, back = false) {
  const n = N[id]; if (!n || n.entry) return;
  if (!back) trail = hop ? [...trail, hop] : [];
  hop = null;
  const model = n.kind === "class" && API && sidOf(n);      // a model in the graph has the same panel as one opened from a route
  if (model && API.models[model]) { $("#side").classList.add("open"); document.body.classList.add("side-open"); return openModel(model, true); }
  const me = panel = { node: id };
  $("#s-back").hidden = !trail.length;
  $("#side .shead").style.setProperty("--c", n.entry ? "#f472b6" : colorOf(n));
  $("#s-title").textContent = titleOf(n);
  $("#s-sub").textContent = n.kind === "library" ? `${n.package} · library` : `${n.entry ? "Route" : KIND[n.kind][1]} · ${where(n)}`;
  $("#side").classList.add("open"); document.body.classList.add("side-open");
  $("#s-body").innerHTML = ""; $("#s-body").scrollTop = 0;
  if (apiMode && FN(n) && stepsOf(id).length) {      // a function of the run's graph: what it did in this run, nothing else
    const sub = () => { $("#s-sub").textContent = `Run at ${new Date(RUN.at).toLocaleTimeString([], { hour12: false })} · ${where(n)}`; }; sub();
    $("#s-body").innerHTML = `<div class="runfn"></div>`; await showIn(n); if (panel === me) sub(); return;      // its last line is known with its code
  }
  if (FN(n) && !n.observed) FACTS ||= await fetch("/api/facts").then((x) => x.json());
  const code = n.kind === "library" ? "" : await codeSection(n);
  if (panel !== me) return;      // something else was opened meanwhile
  $("#s-body").innerHTML = (n.kind === "library" ? sideLibrary(n) : (FN(n) ? `<div class="runfn">${runPart(n)}</div>` : "") + docSection(n.doc) + (FN(n) && !n.observed ? sideFunction(n) : "")) + code;
  markLines(n);
}
$("#s-back").onclick = () => { const p = trail.pop(); if (!p) return; if (p.model) return openModel(p.model, true);
  if (!shown?.pos.has(p.node)) return openSide(p.node, true);
  hop = trail.pop() || null; lit = true; select(p.node); pulse(); };      // in the graph too
$("#s-body").addEventListener("click", (e) => {
  const cn = e.target.closest("[data-call]"); if (cn) { PICK[panel.node] = +cn.dataset.call; return fillRun(N[panel.node]); }
  inPanel(e); });
function inPanel(e) {            // a model or a function named in a panel: open it
  const md = e.target.closest("[data-model]"); if (md) { openModel(md.dataset.model); return true; }
  const r = e.target.closest("[data-go]"); if (!r || !N[r.dataset.go]) return !!e.target.closest(".rbody");
  const from = () => { hop = panel && panel.node !== r.dataset.go ? panel : null; };
  if (shown?.pos.has(r.dataset.go)) { if (!N[r.dataset.go].entry) from(); lit = true; if (!N[r.dataset.go].entry) document.body.classList.add("side-open"); select(r.dataset.go); pulse(); } else if (N[r.dataset.go].entry) { apiRoute = r.dataset.go; renderTree(); } else { from(); openSide(r.dataset.go); }
  return true;
}
$("#s-close").onclick = () => { closeSide(); if (shown) renderFlow(); };

// ------------------------------------------------------------------ running a route
const FORM = {}, PICK = {};      // what was typed, per route; the call looked at, per function
const ms = (t) => (t == null ? "" : t >= 1000 ? `${(t / 1000).toFixed(t >= 10000 ? 1 : 2)} s` : t >= 10 ? `${Math.round(t)} ms` : t >= 0.1 ? `${t.toFixed(1)} ms` : "<0.1 ms");
const deref = (x) => { while (x?.$ref) x = x.$ref.slice(2).split("/").reduce((o, k) => o?.[k.replace(/~1/g, "/").replace(/~0/g, "~")], LIVE.openapi); return x || {}; };
const pathOf = (r) => LIVE.openapi?.paths?.[r.full_path.replace(/:\w+}/g, "}")];      // {name:path} is written {name} there
const opOf = (r) => pathOf(r)?.[r.method.toLowerCase()];
const refName = (ref) => ref.split("/").pop();
// the type of a schema in one line; the models it names; what else is said about it
function typeOf(x) {
  if (!x || x === true) return "any";
  if (x.$ref) return refName(x.$ref);
  const any = x.anyOf || x.oneOf; if (any) return any.map(typeOf).join(" | "); if (x.allOf) return x.allOf.map(typeOf).join(" & ");
  if (x.const !== undefined) return JSON.stringify(x.const);
  if (x.type === "array") return x.prefixItems ? `[${x.prefixItems.map(typeOf).join(", ")}]` : `array<${typeOf(x.items)}>`;
  if (x.type === "object" && typeof x.additionalProperties === "object") return `object<string, ${typeOf(x.additionalProperties)}>`;
  return ([].concat(x.type || (x.properties ? "object" : x.enum ? "enum" : "any")).join(" | ")) + (x.format ? ` (${x.format})` : "");
}
function modelsIn(x, out = new Set()) {
  if (!x || typeof x !== "object") return out;
  if (x.$ref) { const y = deref(x); if (y.properties || y.allOf || y.anyOf || y.oneOf || y.items) out.add(x.$ref); return out; }
  for (const y of [...(x.anyOf || []), ...(x.oneOf || []), ...(x.allOf || []), ...(x.prefixItems || []), x.items, x.additionalProperties]) modelsIn(y, out);
  return out;
}
const BOUNDS = { minimum: "≥", exclusiveMinimum: ">", maximum: "≤", exclusiveMaximum: "<", multipleOf: "multiple of", minLength: "min length", maxLength: "max length", minItems: "min items", maxItems: "max items", pattern: "pattern" };
function notesOf(x) {
  const all = [x, ...(x.anyOf || x.oneOf || [])].map((y) => (y.$ref ? { ...deref(y), ...y } : y)), got = (k) => all.find((y) => y[k] !== undefined)?.[k];
  return [[got("enum") && `one of ${got("enum").map(oneLine).join(", ")}`, x.default !== undefined && `default ${JSON.stringify(x.default)}`, ...Object.entries(BOUNDS).map(([k, t]) => got(k) !== undefined && `${t} ${got(k)}`),
    x.example !== undefined && `example ${oneLine(x.example)}`, x.examples?.length && `example ${oneLine(x.examples[0])}`, x.deprecated && "deprecated"].filter(Boolean).join(" · "), x.description];
}
// a field; one that holds models opens on them, and they are only written when opened: a model may contain itself
function schemaRow(name, x, required) {
  const line = row(`${esc(name)}${required ? "<i>required</i>" : ""}`, esc(typeOf(x)), "", notesOf(x)), refs = [...modelsIn(x)];
  return refs.length ? `<details class="sf"><summary>${line}</summary><div class="kids" data-refs="${esc(JSON.stringify(refs))}"></div></details>` : line + (x.properties ? `<div class="kids">${schemaFields(x)}</div>` : "");
}
function schemaFields(schema) {
  const x = deref(schema), all = [x, ...(x.allOf || []).map(deref)], need = new Set(all.flatMap((y) => y.required || [])), props = Object.assign({}, ...all.map((y) => y.properties));
  const rows = Object.entries(props).map(([k, v]) => schemaRow(k, v, need.has(k)));
  return rows.length ? capped(rows) : row("", esc(typeOf(x)), "", notesOf(x));
}
const schemaHtml = (x) => { const refs = [...modelsIn(x)]; return `<div class="st">${esc(typeOf(x))}</div>` + (refs.length ? refs.map((f) => (refs.length > 1 ? `<div class="st">${esc(refName(f))}</div>` : "") + schemaFields({ $ref: f })).join("") : x.properties ? schemaFields(x) : notesOf(x).some(Boolean) ? row("", "", "", notesOf(x)) : ""); };
const exampleOf = (c) => c.example ?? Object.values(c.examples || {})[0]?.value ?? sample((c.schema?.anyOf || c.schema?.oneOf)?.find((x) => x.type !== "null") || c.schema);
const twoTabs = (one, two) => `<div class="ex"><nav><button type="button" data-ex>Example Value</button><button type="button" data-ex="alt">Schema</button></nav>${one}<div class="sch">${two}</div></div>`;
function responsesOf(op) {
  return Object.entries(op.responses || {}).map(([code, x0]) => { const x = deref(x0), kinds = Object.entries(x.content || {});
    return `<div class="resp" style="--k:${STATUS(code)}"><b>${esc(code)}</b><div><p class="nop">${esc(x.description || "")}${kinds.length ? "" : `<span class="mt">No body</span>`}</p>${kinds.map(([kind, c]) => {
      const js = /[/+]json$/.test(kind), known = c.schema && Object.keys(c.schema).some((k) => k !== "title"), label = js && kinds.length === 1 ? "" : `<p class="nop"><span class="mt" style="margin:0">${esc(kind)}</span></p>`;
      return label + (!known && c.example === undefined && !c.examples ? `<p class="nop" style="padding-top:0">Type not declared</p>` : twoTabs(`<pre class="val one">${js ? json(JSON.stringify(exampleOf(c))) : esc(oneLine(exampleOf(c)))}</pre>`, schemaHtml(c.schema || {}))); }).join("")}</div></div>`; }).join("");
}
function sample(schema, depth = 0) {      // a value that fits a schema: its example or default, else an empty one
  const x = deref(schema);
  if (x.example !== undefined) return x.example;
  if (x.examples?.length) return x.examples[0];
  if (x.default !== undefined) return x.default;
  if (x.const !== undefined) return x.const;
  if (x.enum) return x.enum[0];
  const any = x.anyOf || x.oneOf; if (any) return any.some((y) => y.type === "null") ? null : sample(any[0], depth);
  if (x.allOf) return Object.assign({}, ...x.allOf.map((y) => sample(y, depth)));
  if (x.type === "object" || x.properties) return depth > 5 ? {} : Object.fromEntries(Object.entries(x.properties || {}).map(([k, v]) => [k, sample(v, depth + 1)]));
  if (x.type === "array") return depth > 5 || !x.items ? [] : [sample(x.items, depth + 1)];
  return { integer: x.minimum ?? 0, number: x.minimum ?? 0, boolean: true, string: { "date-time": "2026-01-01T00:00:00Z", date: "2026-01-01", time: "00:00:00", email: "user@example.com", uri: "https://example.com", uuid: "3fa85f64-5717-4562-b3fc-2c963f66afa6" }[x.format] || "string" }[x.type] ?? null;
}
// the fields of a request: from the app's OpenAPI, else from what the code says
function requestOf(r) {
  const doc = pathOf(r), op = doc?.[r.method.toLowerCase()], fields = [];
  if (!op) {
    for (const [, name] of r.full_path.matchAll(/{(\w+)(?::\w+)?}/g)) fields.push({ in: "path", name, required: true, schema: {} });
    for (const f of r.docs.parameters) if (f.in !== "path") fields.push({ in: f.in, name: f.name, required: f.required, schema: {} });
    if (r.docs.body || !r.handler && /POST|PUT|PATCH/.test(r.method)) fields.push({ in: "body", name: "body", media: r.docs.body?.media_type || "application/json", schema: {}, value: "" });
    return fields;
  }
  for (const p of [...(doc.parameters || []), ...(op.parameters || [])].map(deref)) fields.push({ in: p.in, name: p.name, required: p.required, says: p.description, raw: p.schema, schema: deref(p.schema), value: p.example ?? p.schema?.default ?? deref(p.schema).default ?? "" });
  const auth = new Set((op.security || LIVE.openapi.security || []).flatMap((x) => Object.keys(x)));
  for (const k of auth) { const x = deref(LIVE.openapi.components?.securitySchemes?.[k]);
    if (x.type === "apiKey") fields.push({ in: x.in, name: x.name, secret: true, schema: {} });
    else if (x.type === "http" && x.scheme === "basic") fields.push({ in: "auth", how: "basic", name: "user:password", secret: true, schema: {} });
    else fields.push({ in: "auth", how: "bearer", name: "token", secret: true, schema: {} }); }
  const body = deref(op.requestBody), [media, c] = Object.entries(body.content || {})[0] || [];
  if (media && /form/.test(media)) { const x = deref(c.schema);
    for (const [k, v] of Object.entries(x.properties || {})) { const f = deref(v), it = deref(f.items), bin = (y) => y.format === "binary" || y.contentMediaType;
      fields.push({ in: "form", media, name: k, required: (x.required || []).includes(k), raw: v, schema: f, file: bin(f) || bin(it) || (f.anyOf || []).some(bin), many: bin(it), value: v.default ?? f.default ?? "" }); } }
  else if (media) { const v = c.example ?? Object.values(c.examples || {})[0]?.value ?? sample(c.schema);
    fields.push({ in: "body", name: "body", media, required: body.required, schema: {}, value: /json/.test(media) ? JSON.stringify(v, null, 2) : typeof v === "string" ? v : "" }); }
  return fields;
}
const keyOf = (f) => `${f.in}:${f.name}`;
const SECRET = /password|passwd|pwd|passphrase|secret(?!ar)|credential|apikey|authorization|cookie|(private|access|stripe|signing|encryption)key|signature|jwt|ssn$|cardnumber|^cvv|^cvc|^dsn$|databaseurl|connectionstring|sessionid|(^|[a-z])token$|^otp$|^pin$/;      // as _NAMES in show.py
const hiddenField = (f) => [f.schema, ...(f.schema.anyOf || [])].some((x) => x.format === "password") || !/integer|number|boolean/.test(f.schema.type || "") && SECRET.test(f.name.toLowerCase().replace(/[^a-z0-9]/g, ""));
function runForm(r) {
  const typed = FORM[r.id] || {};
  const field = (f) => { const k = esc(keyOf(f)), v = String(typed[keyOf(f)] ?? (typeof f.value === "object" ? JSON.stringify(f.value) : f.value ?? ""));
    const label = `<label>${esc(f.name)}${f.required ? "<i>required</i>" : ""}<small>${f.in === "auth" ? `authorization, ${f.how}` : f.in === "body" ? esc(f.media.split("/").pop()) : f.in}</small></label>`;
    if (f.in === "body") return `<div class="rf wide one">${label}<textarea data-f="${k}" spellcheck="false">${esc(v)}</textarea></div>`;
    const opts = f.schema.enum || (f.schema.type === "boolean" ? ["true", "false"] : null), [limits, says] = notesOf(f.raw || {});
    return `<div class="rf">${label}<div><p class="pnote">${[f.raw ? `<code>${esc(typeOf(f.raw))}</code>` : "", esc(limits || ""), esc(f.says || says || "")].filter(Boolean).join(" · ")}</p>${f.file ? `<input type="file" data-f="${k}"${f.many ? " multiple" : ""}>` : opts ? `<select data-f="${k}">${f.required ? "" : "<option></option>"}${opts.map((o) => `<option${String(o) === v ? " selected" : ""}>${esc(o)}</option>`).join("")}</select>`
      : `<input data-f="${k}" type="${f.secret || hiddenField(f) ? "password" : "text"}" autocomplete="off" spellcheck="false" value="${esc(v)}" placeholder="${esc(f.schema.type || "")}">`}</div></div>`; };
  const all = requestOf(r), body = all.find((f) => f.in === "body"), form = all.filter((f) => f.in === "form"), small = all.filter((f) => f !== body && f.in !== "form"), op = opOf(r), list = (l) => `<div class="rfs">${l.map(field).join("")}</div>`;
  const c = Object.values(deref(op?.requestBody).content || {})[0], head = (f, need) => `<div class="sh">Request body${need ? "<i>required</i>" : ""}${/[/+]json$/.test(f.media) ? "" : `<small>${esc(f.media)}</small>`}</div>`;
  return `<form class="ask${body ? " in" : ""}" novalidate><div>${small.length ? `<div class="sh">Parameters</div>${list(small)}` : `<div class="${body || form.length ? "bo" : ""}"><div class="sh">Parameters</div><p class="nop">No parameters</p></div>`}${form.length ? head(form[0], deref(op?.requestBody).required) + list(form) : ""}`
    + `${body ? head(body, body.required) + (c?.schema ? twoTabs(field(body), schemaHtml(c.schema)) : `<div class="ex">${field(body)}</div>`) : ""}</div>${playBtn(r)}</form><div id="s-runmsg"></div>`;
}
async function buildRequest(r) {
  const at = (f) => $(`#tree [data-f="${CSS.escape(keyOf(f))}"]`), q = new URLSearchParams(), headers = [], cookies = [], form = new FormData();
  let path = r.full_path, body = null, media = null;
  for (const f of requestOf(r)) {
    const el = at(f), v = el.value;
    if (f.required && !v) throw new Error(`${f.name} is required`);
    if (f.in === "path") path = path.replace(new RegExp(`{${f.name}(:\\w+)?}`), () => v);
    else if (f.in === "body") { if (/json/.test(f.media) && v.trim()) try { JSON.parse(v); } catch (e) { throw new Error(`The body is not valid JSON: ${e.message}`); } body = v; media = f.media; }
    else if (f.in === "form") { media = f.media; for (const x of f.file ? el.files : v === "" && !f.required ? [] : [v]) form.append(f.name, x); }
    else if (v === "" && !f.required) continue;
    else if (f.in === "query") (f.schema.type === "array" || (f.schema.anyOf || []).some((x) => x.type === "array") ? v.split(",").map((x) => x.trim()) : [v]).forEach((x) => q.append(f.name, x));
    else if (f.in === "header") headers.push([f.name, v]);
    else if (f.in === "cookie") cookies.push(`${f.name}=${v}`);
    else if (f.in === "auth") headers.push(["authorization", f.how === "basic" ? `Basic ${btoa(v)}` : `Bearer ${v}`]);
  }
  if (cookies.length) headers.push(["cookie", cookies.join("; ")]);
  if (media && body === null) { const x = new Response(/multipart/.test(media) ? form : new URLSearchParams(form)); media = x.headers.get("content-type"); body = new Uint8Array(await x.arrayBuffer()); }
  if (body === "") body = null;
  if (body !== null) headers.push(["content-type", media]);
  const bytes = typeof body === "string" ? new TextEncoder().encode(body) : body || new Uint8Array();
  let bin = ""; for (let i = 0; i < bytes.length; i += 32768) bin += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return { route: r.id, method: r.method, path, query: q.toString(), headers, body: btoa(bin) };
}
const post = (url, data) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }).then((x) => { if (!x.ok) throw new Error(`The app answered ${x.status} to the dashboard`); return x.json(); });
const playButtons = () => document.querySelectorAll("#tree [data-run]").forEach((b) => { const busy = RUN?.route === b.dataset.run && !RUN.done; b.classList.toggle("busy", busy); b.title = busy ? "Stop" : "Run"; });
// the play button of the open route: run it, or stop it
const play = (id) => (RUN?.route === id && !RUN.done ? stopRun() : startRun(API.routes.find((x) => x.id === id)));
const stopRun = () => post("/api/cancel", { id: RUN.id });
const newRun = (route, at = Date.now()) => ({ route, at, steps: [], nodes: new Map(), links: new Map(), pos: new Map(), first: new Map(), ext: new Set(), free: [], response: null, done: false, no: 0, top: 0, past: 0 });
async function startRun(r) {
  let req;
  try { req = await buildRequest(r); } catch (e) { $("#s-runmsg").textContent = e.message; return; }
  $("#s-runmsg").textContent = "";
  const me = RUN = newRun(r.id);
  for (const k in PICK) delete PICK[k];
  lit = false; current = "api"; closeSide(); setBig(false); $("#tree .rr.sel")?.scrollIntoView({ block: "nearest" }); showRun();
  try {
    me.id = (await post("/api/run", req)).id;
    await Promise.allSettled($("#explorer").getAnimations().map((a) => a.finished));      // the side bar is in place before the first card
    for (let since = 0; !me.done && RUN === me;) {
      const x = await fetch(`/api/run?id=${me.id}&since=${since}`).then((y) => y.json());
      if (RUN !== me) return;
      since += x.events.length;
      const wait = Math.min(160, 4000 / Math.max(1, x.events.filter((e) => e.t === "start").length));      // a run is faster than the eye: its cards appear one after the other
      for (const e of x.events) {
        const had = me.nodes.size; take(me, e);
        if (me.nodes.size > had && !document.hidden && !still.matches) { showRun(); await new Promise((ok) => setTimeout(ok, wait)); if (RUN !== me) return; }
      }
      me.done = x.done; if (x.done) for (const [id, w] of me.nodes) if (w.state === "now" && id !== me.route) mark(me, id);      // stopped before they finished
      if (x.events.length || x.done) showRun();
      if (!x.done) await new Promise((ok) => setTimeout(ok, 120));
    }
  } catch (e) { me.done = true; me.response = { error: { text: `Connection with the app lost: ${e.message}`, trace: "" }, headers: [], body: "" }; showRun(); }
}
function cardOf(e) {         // a recorded function -> its card: the same function is the same card, whoever called it
  const id = `run:${e.file}:${e.qualname}:${e.line}`, inside = e.qualname.split(".").at(-2);
  N[id] ||= { id, kind: inside && inside !== "<locals>" ? "method" : "function", name: e.name, full: e.qualname, file: e.file, line: e.line, first: e.line, observed: true };
  return id;
}
let FNAT = null;
function nodeOf(step) {          // a recorded function -> its node; its first line can be a decorator's
  if (!FNAT) { FNAT = {}; for (const n of G.nodes) if (FN(n)) (FNAT[`${n.file}:${n.name.replace(/@\d+$/, "")}`] ||= []).push(n); for (const k in FNAT) FNAT[k].sort((a, b) => a.line - b.line); }
  return (FNAT[`${step.file}:${step.name}`] || []).find((n) => n.line >= step.line)?.id;
}
function linkFor(a, b) {         // how the graph goes from a to b: a link, or two through a library; null when it has none
  if ((OUTI[a] || []).some((l) => l.b === b)) return [[a, b]];
  const lib = (OUTI[a] || []).find((l) => N[l.b]?.kind === "library" && (OUTI[l.b] || []).some((x) => x.b === b));
  return lib ? [[a, lib.b], [lib.b, b]] : null;
}
// The number of a step: one more than everything that had to finish before it. Steps that overlap get the same number.
// top: the highest number inside a step; past: the highest number among the calls a step has finished
const callerOf = (run, s) => (s.parent == null ? run : run.steps[s.parent]);
function rise(run, s) {          // tell the callers how far this step went
  for (let up; s !== run; s = up) { up = callerOf(run, s); up.top = Math.max(up.top, s.top); if (s.over || s.gave) up.past = Math.max(up.past, s.top); }
}
function numbers(all) {          // of a node that ran several times: 8, or 3·9, or 3·9+
  const no = [...new Set(all.map((s) => s.no))].sort((a, b) => a - b);
  return no.slice(0, 2).join("·") + (no.length > 2 ? "+" : "");
}
function take(run, e) {
  if (e.t === "response") return void (run.response = e);
  if (e.t === "net") {
    const s = run.steps[e.id]; if (!s) return;
    const at = e.port ? `${e.host}:${e.port}` : e.host; (s.net ||= new Set()).add(at); run.ext.add(s.node); ((s.netAt ||= {})[e.line] ||= new Set()).add(at);
    if (s.node) ((NET[s.node] ||= {})[e.line] ||= new Set()).add(at);
    return;
  }
  if (e.t === "wire") return void (run.steps[e.id] && (run.steps[e.id].wire ||= []).push(e));
  if (e.t === "start") begin(run, e);
  if (e.t === "end") Object.assign(run.steps[e.id], { ms: e.ms, value: e.value, error: e.error === "Stopped" ? undefined : e.error, lines: e.lines, items: e.items, vars: e.vars, seen: e.seen, texts: e.texts, spans: e.spans, own: e.own, head: e.head, caught: e.caught, over: e.error !== "Stopped" });
  if (e.t === "yield") run.steps[e.id].gave = true;
  if (e.t === "end" || e.t === "yield") rise(run, run.steps[e.id]);
  const id = run.steps[e.id]?.node; if (id) mark(run, id);
}
function begin(run, e) {         // a function starts: its card, and the link from the one that called it
  const s = run.steps[e.id] = { ...e, node: cardOf(e), depth: e.parent == null ? 0 : run.steps[e.parent].depth + 1 };
  const up = callerOf(run, s); s.no = s.top = Math.max(up.no, up.past) + 1; s.past = 0; rise(run, s);
  let from = e.parent == null ? run.route : up.node; const link = (a, b) => { const k = `${a}>${b}`; if (!run.links.has(k)) run.links.set(k, { a, b }); if (a !== b && !run.first.has(b)) run.first.set(b, a); };
  if (e.via && e.parent != null) {      // the call went through a library
    const box = `lib:${from}:${e.via.package}`; N[box] ||= { id: box, kind: "library", name: e.via.package, package: e.via.package };
    link(from, box); run.nodes.has(box) || run.nodes.set(box, { state: "ran" }); from = box;
  }
  link(from, s.node); run.nodes.has(s.node) || run.nodes.set(s.node, {});
  return s;
}
function mark(run, id) {         // what the card of a function says
  const mine = run.steps.filter((s) => s?.node === id), busy = mine.some((s) => !s.over);
  run.nodes.set(id, { no: numbers(mine), state: busy ? "now" : mine.some((s) => s.error) ? "bad" : "ran", text: busy ? (run.done ? "not finished" : "running") : (mine.length > 1 ? `${mine.length} × · ` : "") + ms(Math.max(...mine.map((s) => s.ms))) });
}
const answered = (run, status, took, cut = false) => run.nodes.set(run.route, { state: cut ? "now" : !status || status >= 400 ? "bad" : "ran", text: cut ? "not finished" : `${status ?? "error"} · ${ms(took)}` });
// a saved run, replayed in the order it happened: the same cards, in the same places, as when it was drawn live
const SAVED = new Map();
function savedRun(d) {
  if (SAVED.has(d.run.id)) return SAVED.get(d.run.id);
  const name = `${d.run.method} ${d.run.route}`, route = API.routes.find((r) => `${r.method} ${r.full_path}` === name)?.id || `gone:${name}`, run = newRun(route, d.run.started_at / 1000);
  N[route] ||= { id: route, kind: "run", entry: true, name, file: "", line: 0 };
  answered(run, d.run.status, d.run.duration_us / 1000, d.run.stopped && !d.run.status);
  for (const c of d.calls) {
    const s = begin(run, { id: c.step, parent: run.steps[c.parent_step] ? c.parent_step : null, qualname: c.qualname, file: c.file, line: c.line, name: c.qualname.split(".").pop(), via: c.via_package && { package: c.via_package } });
    const x = c.detail || {};
    Object.assign(s, { over: c.duration_us != null && !(d.run.stopped && c.output == null && !c.error_no && !c.items), ms: (c.duration_us || 0) / 1000, error: c.error_no && (d.errors.find((e) => e.no === c.error_no)?.message || "Error"), args: c.input, value: c.output ?? undefined, items: c.items,
      from_line: x.from_line, lines: x.lines || [], seen: x.seen, texts: x.texts, spans: x.spans, own: x.own, head: x.head, vars: x.vars, caught: x.caught, wire: x.wire });
  }
  for (const c of d.calls) run.steps[c.step].no = c.order_no;      // the number it got then
  for (const x of d.external) { const s = run.steps[x.step]; if (!s) continue;
    run.ext.add(s.node); (s.net ||= new Set()).add(place(x)); ((s.netAt ||= {})[s.line + x.line_offset] ||= new Set()).add(place(x)); }
  run.done = true; for (const id of new Set(run.steps.filter(Boolean).map((s) => s.node))) mark(run, id);
  SAVED.set(d.run.id, run); return run;
}
function showRun() {
  playButtons();
  const r = RUN.route; if (RUN.response) answered(RUN, RUN.response.status, RUN.response.ms, RUN.response.error?.text === "Stopped"); else RUN.nodes.set(r, { state: "now", text: "running" });
  if (current && !document.body.classList.contains("ov")) { renderFlow(false); }
  if (apiRoute === r && $("#runout")) $("#runout").innerHTML = runResult(API.routes.find((x) => x.id === r));
  if (!inRuns() && panel?.node && box()) fillRun(N[panel.node]);
}
function runResult(r) {
  if (RUN?.route !== r.id) return "";
  const x = RUN.response;
  if (!x) return "";
  return `<div class="sh">Response${x.status ? `<em class="code" style="--c:${STATUS(x.status)}">${x.status}</em>` : ""}<small>${ms(x.ms)}</small></div>`
    + (x.body ? `<div class="ex"><pre class="val">${json(x.body)}</pre></div>` : x.error ? "" : `<p class="nop">No body</p>`) + (x.error ? `<div class="ex"><pre class="val err">${esc(x.error.text)}</pre></div>` : "");
}
// the run a panel shows: the live one in API, the saved one picked in Runs
const inRuns = () => document.body.classList.contains("rv") || inCmp(), inCmp = () => document.body.classList.contains("cv");
const LOOK = { run: null, node: null, rid: 0 };
const lookRun = () => (inRuns() ? LOOK.run : RUN), lookNode = () => N[inRuns() ? LOOK.node : panel?.node];
const box = () => document.querySelector(inCmp() ? `#cmpv .chalf[data-half="${LOOK.half}"] .runfn` : inRuns() ? "#runs .runfn" : "#side .runfn");
const nthOf = (n) => (inCmp() ? CMP.picks[LOOK.half]?.nth ?? 0 : inRuns() ? LOG.pick?.nth ?? 0 : PICK[n.id] ?? 0);
const stepsOf = (id, run = lookRun()) => (run ? run.steps.filter((s) => s?.node === id) : []);
const NET = {};                  // function -> line -> the addresses it sent something to, from every run since the page was opened
const runPart = (n) => runSteps(n);
function runSteps(n) {           // what a function did in the run: one call of it, picked when it ran several times
  const all = stepsOf(n.id); if (!all.length) return "";
  const i = Math.min(nthOf(n), all.length - 1), s = all[i], run = lookRun(), val = (name, v) => `<div class="vl">${esc(name)}</div><pre class="val">${highlightPy(v).replace(/<\/span>\n?<span class="l">/g, "</span>\n<span class=\"l\">")}</pre>`;
  const calls = run.steps.filter((x) => x && x.parent === s.id).length, out = [...(s.net || [])];
  const facts = [["Time", s.over ? ms(s.ms) : run.done ? "Not finished" : "Running"], ["Ran", `${all.length} time${all.length > 1 ? "s" : ""}`], ["Function calls", String(calls)],
    ["External calls", out.length ? out.map(esc).join("<br>") : "0"], ...(s.error ? [["Error", `<span class="bad">${esc(String(s.error).split("\n")[0])}</span>`]] : []),
    ...(s.caught?.length ? [["Handled errors", s.caught.map((c) => `<span class="bad">${esc(c.error.split("\n")[0])}</span> · line ${c.line}`).join("<br>")]] : [])];
  return `<div class="io"><section class="iocard run"><h4><i></i>Execution</h4>${all.length > 1 ? `<div class="calln">${all.slice(0, 60).map((_, k) => `<button data-call="${k}" class="${k === i ? "on" : ""}">${k + 1}</button>`).join("")}</div>` : ""}${facts.map(([a, b]) => row(a, b)).join("")}</section>
    ${CODE[n.id] ? `<section class="iocard code"><h4><i></i>Code</h4>${CODE[n.id]}</section>` : ""}
    ${outside(s)}
    ${s.over ? `<section class="iocard ${s.error ? "err" : "out"}"><h4><i></i>${s.error ? "Raised" : s.value === undefined ? "Yielded" : "Returned"}</h4>${s.error ? `<pre class="val err">${esc(s.error)}</pre>` : s.value === undefined ? `<p class="none">${s.items} item${s.items === 1 ? "" : "s"}</p>` : `<pre class="val">${esc(s.value)}</pre>`}</section>` : ""}</div>`;
}
function outside(s) {            // each external call: where to, from which line; what was sent and what came back, when Python code sent it
  const lines = new Map(); for (const [l, to] of Object.entries(s.netAt || {})) lines.set(+l, [...to]);
  for (const w of s.wire || []) if (!lines.has(w.line)) lines.set(w.line, []);
  if (!lines.size) return "";
  const size = (b) => (b >= 1024 ? `${(b / 1024).toFixed(b >= 10240 ? 0 : 1)} KB` : `${b} bytes`);
  const items = [...lines].sort((a, b) => a[0] - b[0]).map(([l, to]) => { const ws = (s.wire || []).filter((w) => w.line === l), name = `<b>${esc(to.join(", ") || "connection")}</b><span>line ${l}</span>`;
    if (!ws.length) return `<div class="sr xc0">${name}<em>content not seen: sent by code written in C</em></div>`;
    return ws.map((w) => `<details class="sf xc"><summary class="sr">${name}<em>${size(w.sent)} sent · ${size(w.got)} back</em><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></summary>`
      + `<div class="ba">Sent</div><pre class="val">${esc(w.out || "")}</pre><div class="ba">Received</div><pre class="val">${w.back ? esc(w.back) : "Nothing came back"}</pre></details>`).join(""); });
  return `<section class="iocard ext"><h4><i></i>External calls<span class="sp">${lines.size}</span></h4>${items.join("")}</section>`;
}
// the code of the function, its variables coloured: a click on one shows its value before the function ran, and after
const CODE = {};                 // function -> its code
const stepOf = (n) => { const all = stepsOf(n.id); return all[Math.min(nthOf(n), all.length - 1)]; };
async function showIn(n) {       // fill the panel; the code comes once it is read
  fillRun(n); if (CODE[n.id] !== undefined) return;
  CODE[n.id] = ""; CODE[n.id] = (await codeSection(n)).replace(/^<h3>[\s\S]*?<\/h3>/, "") || undefined;      // nothing: asked again next time
  if (lookNode() === n) fillRun(n);
}
const varsOf = (s) => new Map((s.over ? s.vars || [] : s.args.map((a) => ({ name: a.name, before: a.value }))).map((x) => [x.name, x]));
function fillRun(n) {
  const el = box(); if (!el) return; el.innerHTML = runPart(n); markLines(n); hideTip(); callsIn(n);
  const s = stepOf(n); if (!s) return;      // it has not run yet in this run
  const vars = varsOf(s), own = s.own && new Set(s.own); if (!vars.size) return;
  el.querySelector("pre.code")?.querySelectorAll(".l").forEach((l, i) => { l.dataset.i = i;
    if (own && !own.has(n.line + i) && n.line + i > s.head) return;      // a function written inside this one: its variables are its own
    const walk = document.createTreeWalker(l, NodeFilter.SHOW_TEXT), texts = [];
    while (walk.nextNode()) { const p = walk.currentNode.parentElement; if (p === l || p.matches(".tk-k, .tk-b")) texts.push(walk.currentNode); }
    for (const t of texts) {
      const parts = t.data.split(/(?<![.\w])([A-Za-z_]\w*)(?!\w|=(?!=))/); if (!parts.some((x, k) => k % 2 && vars.has(x))) continue;
      const f = document.createDocumentFragment();
      parts.forEach((x, k) => { if (k % 2 && vars.has(x)) { const b = document.createElement("span"); b.className = "vr"; b.dataset.v = x; b.textContent = x; f.append(b); } else if (x) f.append(x); });
      t.replaceWith(f);
    }
  });
}
// the functions it called, on the line that called them: own colour, their run under the pointer, a click opens them
function callsIn(n) {
  const s = stepOf(n), code = box()?.querySelector("pre.code"); if (!s || !code) return;
  const at = new Map(); for (const k of lookRun().steps) if (k && k.parent === s.id && k.from_line != null) (at.get(k.from_line) || at.set(k.from_line, []).get(k.from_line)).push(k);
  for (const [ln, kids] of at) {
    const l = code.querySelector(`.l[data-i="${ln - n.line}"]`) || code.querySelectorAll(".l")[ln - n.line]; if (!l) continue;
    const left = [], byName = new Map();
    for (const k of kids) (k.via ? left : (byName.get(k.name) || byName.set(k.name, []).get(k.name))).push(k);
    for (const [name, ks] of byName) {
      const walk = document.createTreeWalker(l, NodeFilter.SHOW_TEXT); let hit = null;
      while (!hit && walk.nextNode()) { const t = walk.currentNode, m = t.parentElement === l && new RegExp(`(?<![\\w])${name}(?=\\s*\\()`).exec(t.data); if (m) hit = [t, m.index]; }
      if (!hit) { left.push(...ks); continue; }
      const [t, i] = hit, rest = t.splitText(i); rest.splitText(name.length);
      const b = document.createElement("span"); b.className = "cl2"; b.dataset.ks = ks.map((k) => k.id).join(); b.textContent = name; rest.replaceWith(b);
    }
    if (left.length) l.insertAdjacentHTML("beforeend", `<span class="cl2 lc" data-ks="${left.map((k) => k.id).join()}">${esc(left[0].via?.package || left[0].name)} · ${left.length} call${left.length > 1 ? "s" : ""}</span>`);
  }
}
let tipAt = null, tipOn = 0, tipOff = 0;      // what the floating box is next to; timers to open and to close it
const tipOpen = () => tip.classList.contains("on");
function placeTip(b, kind, html) {     // under the word, its arrow on it; above when there is no room below. Sizes follow the line of code
  const was = tipOpen() && tipAt?.isConnected; tipAt = b; tip.dataset.kind = kind; tip.innerHTML = `<div class="tb">${html}</div>`;
  const r = b.getBoundingClientRect(), box = b.closest("#side, .xside").getBoundingClientRect(), gap = r.height * 0.6;
  tip.style.maxWidth = `${box.width - 2 * gap}px`;      // inside the panel, and inside the window: on the side with more room when it does not fit
  const down = box.bottom - r.bottom - 2 * gap, upward = r.top - box.top - 2 * gap, below = tip.offsetHeight <= down || down >= upward;
  tip.firstChild.style.maxHeight = `${Math.min(below ? down : upward, innerHeight * 0.6)}px`;
  const w = tip.offsetWidth, h = tip.offsetHeight, left = Math.max(box.left + gap, Math.min(r.left - gap, box.right - w - gap));
  tip.style.setProperty("--ax", `${Math.max(gap, Math.min(r.left + r.width / 2 - left, w - gap))}px`);
  tip.classList.toggle("up", !below);
  if (!was) tip.style.transition = "none";      // a box that opens appears in place; one already open moves to the new word
  tip.style.left = `${left}px`; tip.style.top = `${below ? r.bottom + gap : r.top - gap - h}px`;
  if (!was) { void tip.offsetWidth; tip.style.transition = ""; }
  tip.classList.add("on");
}
function showCall(b, k = 0) {    // one call: its time, what it received and gave back; several functions: one line each
  const ks = b.dataset.ks.split(",").map((i) => lookRun().steps[i]).filter(Boolean); if (!ks.length) return;
  const v = (t) => `<pre class="val">${highlightPy(t)}</pre>`, one = new Set(ks.map((x) => x.node)).size === 1;
  let html;
  if (!one) html = `<div class="vh"><b>${esc(ks[0].via?.package || "")}</b><span class="vk">${ks.length} calls</span></div>`
    + ks.slice(0, 80).map((x) => `<div class="tr go" data-open="${x.id}"><span class="who"><code>${esc(x.name)}()</code></span><span class="meta">${x.over ? ms(x.ms) : "running"}</span></div>`).join("");
  else { const x = ks[Math.min(k, ks.length - 1)];
    html = `<div class="vh"><b>${esc(x.name)}()</b><span class="vk">${x.over ? ms(x.ms) : "running"}${x.net ? ` · ${[...x.net].map(esc).join(", ")}` : ""}</span>${ks.length > 1 ? `<span class="vp">${ks.slice(0, 60).map((_, i) => `<button data-ck="${i}" class="${i === k ? "on" : ""}">${i + 1}</button>`).join("")}</span>` : ""}</div>`
      + `<div class="ba">Received</div>${x.args.length ? x.args.map((a) => `<div class="ba an">${esc(a.name)}</div>${v(a.value)}`).join("") : `<p class="none">No arguments</p>`}`
      + (x.over ? `<div class="ba">${x.error ? "Raised" : "Returned"}</div>${x.error ? `<pre class="val err">${esc(x.error)}</pre>` : x.value === undefined ? `<p class="none">${x.items} items</p>` : v(x.value)}` : ""); }
  tip.dataset.k = k; lightVar(null); placeTip(b, "call", html);
}
const openCall = (x) => { hideTip();
  if (inCmp()) { const all = stepsOf(x.node); CMP.picks[LOOK.half] = { run: LOOK.rid, steps: all.map((k) => k.id), nth: all.indexOf(x) }; return renderCompare(); }
  if (inRuns()) { const all = stepsOf(x.node); LOG.pick = { run: LOOK.rid, steps: all.map((k) => k.id), nth: all.indexOf(x) }; return renderRuns(); }
  PICK[x.node] = stepsOf(x.node).indexOf(x); hop = panel && panel.node !== x.node ? panel : null; document.body.classList.add("side-open"); lit = true; select(x.node); pulse(); };
document.addEventListener("click", (e) => {
  const vp = e.target.closest?.("#vtip [data-vp]"); if (vp && tipAt) return showVar(tipAt, +vp.dataset.vp);
  const ck = e.target.closest?.("#vtip [data-ck]"); if (ck && tipAt) return showCall(tipAt, +ck.dataset.ck);
  const go = e.target.closest?.("#vtip [data-open]"); if (go) return openCall(lookRun().steps[go.dataset.open]);
  const cl = e.target.closest?.(".runfn .cl2"); if (!cl) return;
  const ks = cl.dataset.ks.split(",").map((i) => lookRun().steps[i]); if (new Set(ks.map((x) => x.node)).size === 1) openCall(ks[tipOpen() ? +tip.dataset.k || 0 : 0]);
});
// a variable under the pointer: its values float over the code, next to it
const tip = document.body.appendChild(Object.assign(document.createElement("div"), { id: "vtip" }));
function showVar(b, k = null) {     // its value at that line: after the statement it is in ran, each time it ran
  const n = lookNode(), s = n && stepOf(n), name = b.dataset.v; if (!s) return;
  const line = n.line + +b.closest(".l").dataset.i, v = (t) => `<pre class="val">${highlightPy(t)}</pre>`;
  const at = Object.entries(s.spans || {}).map(([a, z]) => [+a, z]).filter(([a, z]) => a <= line && line <= z).sort((x, y) => y[0] - x[0])[0]?.[0];
  const head = line <= (s.head ?? n.line), vals = head ? [varsOf(s).get(name)?.before].filter((x) => x != null) : (s.seen?.[at] || []).map((p) => s.texts[p[name]]).filter((x) => x != null);
  const i = Math.min(k ?? vals.length - 1, vals.length - 1), many = vals.length > 1;
  const note = head ? "when it was called" : !s.over ? "running" : !vals.length ? ((s.lines || []).includes(line) || at != null ? "" : "this line did not run") : many ? `after line ${at} · pass` : `after line ${at}`;
  lightVar(name); placeTip(b, "var", `<div class="vh"><b>${esc(name)}</b><span class="vk">${note}</span>${many ? `<span class="vp">${vals.map((_, x) => `<button data-vp="${x}" class="${x === i ? "on" : ""}">${x + 1}</button>`).join("")}</span>` : ""}</div>`
    + (vals.length ? v(vals[i]) : `<p class="none">${note ? "No value" : "Not recorded on this line"}</p>`));
}
const lightVar = (name) => document.querySelectorAll(".runfn .vr").forEach((x) => x.classList.toggle("on", x.dataset.v === name));      // the same variable, everywhere in the code
const hideTip = () => { clearTimeout(tipOn); tip.classList.remove("on"); tipAt = null; lightVar(null); };
document.addEventListener("pointerover", (e) => {     // a short wait before opening, so passing over the code opens nothing; once open, it follows the pointer
  const b = e.target.closest?.(".runfn .vr, .runfn .cl2");
  if (b) { clearTimeout(tipOff); clearTimeout(tipOn); if (b === tipAt && tipOpen()) return;
    const show = () => (b.matches(".vr") ? showVar(b) : showCall(b)); return tipOpen() ? show() : (tipOn = setTimeout(show, 90)); }
  clearTimeout(tipOn);
  if (e.target.closest?.("#vtip")) return clearTimeout(tipOff);
  if (tipOpen()) { clearTimeout(tipOff); tipOff = setTimeout(hideTip, 180); }      // time to move onto it, to scroll a long value
});
document.addEventListener("scroll", (e) => { if (!tip.contains(e.target)) hideTip(); }, true);
function markLines(n) {          // the lines that ran, in the code of the panel
  const s = stepOf(n), hit = new Set(s?.lines || []), net = s?.netAt || {};
  (inRuns() ? box()?.querySelectorAll("pre.code .l") || [] : document.querySelectorAll("#s-body pre.code .l")).forEach((el, i) => { const to = net[n.line + i]; el.classList.toggle("hit", hit.has(n.line + i)); el.classList.toggle("net", !!to); if (to) el.dataset.net = [...to].join(" · "); });
}

// ------------------------------------------------------------------ runs: every call of a route, saved
const LOG = { runs: [], only: "", route: 0, open: new Set(), full: {}, calls: new Set(), tab: {}, total: 0, routes: [], more: false, timer: 0 };
const at2 = (us) => { const d = new Date(us / 1000), t = d.toLocaleTimeString([], { hour12: false }); return d.toDateString() === new Date().toDateString() ? [t, "Today"] : [t, d.toLocaleDateString([], { day: "numeric", month: "short" })]; };
const place = (x) => (x.port ? `${x.host}:${x.port}` : x.host), shortErr = (x) => x.exception.split(".").pop() + (x.code ? ` ${x.code}` : "");
const spot = (f) => f.place.replace(/<[^>]*>/g, "");
const logUrl = (more) => `/api/runs?only=${LOG.only}&route=${LOG.route}${more}`;
async function showRuns() {
  closeSide(); current = null; apiMode = false;
  document.body.classList.remove("api", "inv", "cv", "mv"); document.body.classList.add("ov", "rv");
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "runs"));
  await loadApi();
  await loadRuns();
  clearInterval(LOG.timer);
  LOG.timer = setInterval(async () => {
    if (!document.body.classList.contains("rv")) return clearInterval(LOG.timer);
    if (document.hidden) return;
    const key = LOG.only + LOG.route, x = await fetch(logUrl(`&after=${LOG.runs[0]?.id || 0}`)).then((r) => r.json()).catch(() => null);
    if (!x || key !== LOG.only + LOG.route) return;
    const have = new Set(LOG.runs.map((r) => r.id)), fresh = x.runs.filter((r) => !have.has(r.id));
    if (fresh.length || x.total !== LOG.total) { LOG.runs.unshift(...fresh); Object.assign(LOG, { total: x.total, routes: x.routes }); renderRuns(); }
  }, 1500);
}
async function loadRuns(more = false) {
  const r = await fetch(logUrl(more ? `&before=${LOG.runs.at(-1).id}` : ""));
  const x = r.ok ? await r.json() : { runs: [], routes: [], total: 0, off: true };
  Object.assign(LOG, x, { runs: more ? [...LOG.runs, ...x.runs] : x.runs, more: x.runs.length === 100 }); renderRuns();
}
const PLAIN = new Set("JSON List Text Number Boolean Form File Image Page Stream Redirect Parameters Headers Messages Data".split(" ").concat("Validation error"));      // the other labels are the project's classes, or a type such as audio/mpeg
const kindOf = (t, tip) => `<div title="${esc(tip || "")}"><b class="${!t || t === "Nothing" ? "none" : PLAIN.has(t) || t.includes("/") ? "" : "cls"}">${esc(t || "–")}</b></div>`;
const pills = (list, c, max = 2) => (list.length ? `<div class="pills" title="${esc(list.map(([a, n]) => a + (n ? ` × ${n}` : "")).join("\n"))}">${list.slice(0, max).map(([a, n]) => `<span class="pill2" style="--c:${c(a)}"><span>${esc(a)}</span>${n ? `<i>× ${n}</i>` : ""}</span>`).join("")}${list.length > max ? `<span class="pill2 more">+${list.length - max}</span>` : ""}</div>` : `<div><b class="none">–</b></div>`);
const errText = (e) => { const own = e.exception.split(".").pop() + ": ", t = e.message || ""; return t.startsWith(own) ? t.slice(own.length) : t; };
const shortFn = (q) => `${q.split("<locals>.").pop()}()`;
const pair = ([n, t]) => `<div class="nrow two2"><b>${esc(n)}</b><div>${t ? `<em>${esc(t)}</em>` : ""}</div></div>`;
const runDetail = (d) => { const p = runParts(d); return menuBox(d.run.id, p.menu, p.show); };
const XCTL = `<div class="xctl"><button class="btn icon" data-xz="out" title="Zoom out"><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></button><button class="btn icon" data-xz="in" title="Zoom in"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button><button class="btn icon" data-xz="fit" title="Fit"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div>`;
const XW = 210, XH = 44;
function execGraph(d, pick = LOG.pick, key = d.run.id) {
  const run = savedRun(d), { pos, links, box } = layout(run), open = pick?.run === d.run.id, at = open ? run.steps[pick.steps[0]]?.node : null;
  const of = new Map(); for (const s of run.steps) if (s) (of.get(s.node) || of.set(s.node, []).get(s.node)).push(s.id);
  const t = document.createElement("template"); t.innerHTML = [...pos.keys()].map(card).join("");
  for (const el of t.content.children) {
    const id = el.dataset.id, p = pos.get(id), steps = of.get(id); dress(el, id, run);
    el.style.left = `${p.x - box.x}px`; el.style.top = `${p.y - box.y}px`; el.classList.toggle("sel", id === at); if (steps) el.dataset.steps = `${d.run.id}:${steps.slice(0, 50).join()}`;
  }
  return `<div class="xrow"><div class="xg" data-xg="${key}" data-w="${box.w}" data-h="${box.h}"><div class="xw same" style="width:${box.w}px;height:${box.h}px"><svg class="edges" viewBox="${box.x} ${box.y} ${box.w} ${box.h}" width="${box.w}" height="${box.h}">${edgesHtml(pos, links, at)}</svg>${[...t.content.children].map((el) => el.outerHTML).join("")}</div>${XCTL}</div>${open ? pickPanel(d, pick) : ""}</div>`;
}
// the view of each graph: {x, y, k} once the user moved it, else the whole graph
const CAM = {}, fitOf = (x) => { const w = +x.dataset.w, h = +x.dataset.h, k = Math.min(1, Math.max(ZMIN, Math.min((x.clientWidth - 48) / w, (x.clientHeight - 76) / h))); return { k, x: Math.max(24, (x.clientWidth - w * k) / 2), y: Math.max(26, (x.clientHeight - h * k) / 2) }; };
function place2(x) {
  const c = CAM[x.dataset.xg] || fitOf(x), sel = CAM[x.dataset.xg] && x.querySelector(".card.sel");
  if (sel) { const at = (p, size, v, end) => (p * c.k + v < 20 ? 20 - p * c.k : (p + size) * c.k + v > end - 24 ? end - 24 - (p + size) * c.k : v); c.x = at(sel.offsetLeft, sel.offsetWidth + 16, c.x, x.clientWidth); c.y = at(sel.offsetTop, sel.offsetHeight, c.y, x.clientHeight - 36); }      // never hidden by the panel
  x.firstChild.style.transform = `translate(${c.x}px,${c.y}px) scale(${c.k})`;
}
function zoom2(x, f, px = x.clientWidth / 2, py = x.clientHeight / 2) {
  const id = x.dataset.xg, c = CAM[id] || fitOf(x), k = Math.min(2.5, Math.max(ZMIN, c.k * f));
  CAM[id] = { k, x: px - (px - c.x) * (k / c.k), y: py - (py - c.y) * (k / c.k) }; show2(x);
}
const show2 = (x) => { const c = CAM[x.dataset.xg] || fitOf(x); x.firstChild.style.transform = `translate(${c.x}px,${c.y}px) scale(${c.k})`; };
const glide = (x) => { x.classList.add("glide"); setTimeout(() => x.classList.remove("glide"), 260); };
const zoomKey = (z, x) => { glide(x); if (z.dataset.xz === "fit") { delete CAM[x.dataset.xg]; return show2(x); } zoom2(x, z.dataset.xz === "in" ? 1.2 : 1 / 1.2); };
let pull = null, pulled = false;   // a graph being dragged
document.addEventListener("pointerdown", (e) => {
  pulled = false; const x = e.target.closest(".xg"); if (!x || e.button || e.target.closest(".card[data-steps], .card[data-mid], .xctl")) return;
  const c = CAM[x.dataset.xg] || fitOf(x); pull = { id: x.dataset.xg, x: e.clientX - c.x, y: e.clientY - c.y, k: c.k, from: [e.clientX, e.clientY] }; e.preventDefault();
});
addEventListener("pointermove", (e) => {
  if (!pull || (!pulled && Math.hypot(e.clientX - pull.from[0], e.clientY - pull.from[1]) < 4)) return;
  pulled = true; CAM[pull.id] = { x: e.clientX - pull.x, y: e.clientY - pull.y, k: pull.k };
  const x = $(`.xg[data-xg="${pull.id}"]`); if (x) { x.classList.add("dragging"); show2(x); }
});
for (const t of ["pointerup", "pointercancel"]) addEventListener(t, () => { if (pull) $(`.xg[data-xg="${pull.id}"]`)?.classList.remove("dragging"); pull = null; });
document.addEventListener("wheel", (e) => {      // a pinch, or ctrl / cmd with the wheel: among the runs, the wheel alone scrolls the page
  const x = e.target.closest?.(".xg"); if (!x || !(e.ctrlKey || e.metaKey || x.closest("#mapv, #cmpv"))) return;
  e.preventDefault(); const r = x.getBoundingClientRect(); zoom2(x, Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX - r.left, e.clientY - r.top);
}, { passive: false });
addEventListener("resize", () => document.querySelectorAll(".xg").forEach(show2));
function pickPanel(d, p = LOG.pick) {          // next to the graph, in the same area: the same panel as in API, for this saved run
  const run = savedRun(d), st = run.steps[p.steps[p.nth]]; if (!st) return "";
  Object.assign(LOOK, { run, node: st.node, rid: d.run.id }); const n = N[st.node];
  return `<aside class="xside" data-xside data-k="${p.run}:${p.steps[p.nth]}"><header><i style="--c:${st.error ? "#f87171" : "#60a5fa"}"></i><div><h5>${esc(titleOf(n))}</h5><small>Run at ${new Date(run.at).toLocaleTimeString([], { hour12: false })} · ${esc(where(n))}</small></div><button class="btn icon" data-xclose title="Close"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></header><div class="runfn"></div></aside>`;
}
function menuBox(id, menu, show) {      // a menu, and under it the one thing that is picked
  const on = show[LOG.tab[id]] && menu.find(([k]) => k === LOG.tab[id])[2] !== 0 ? LOG.tab[id] : "input";
  return `<div class="rd2"><div class="rmenu">${menu.map(([k, t, n]) => `<button class="ichip${k === on ? " on" : ""}" data-tab="${id}:${k}" aria-pressed="${k === on}"${n === 0 ? " disabled" : ""}>${t}${n == null ? "" : ` <b>${n}</b>`}</button>`).join("")}</div><section class="iocard">${show[on]()}</section></div>`;
}
function runRow(r) {
  const cell = (v, tip = "") => `<div${tip ? ` title="${esc(tip)}"` : ""}><b>${esc(v)}</b></div>`, none = () => `<div><b class="none">–</b></div>`;
  const tag = (t, c) => `<span class="tag" style="--c:${c}">${esc(t)}</span>`, [t, day] = at2(r.started_at);
  const errs = new Map(); for (const e of r.errors) errs.set(shortErr(e), !!errs.get(shortErr(e)) || !e.caught);      // class -> was one of them not handled
  return `<div class="runrow${LOG.open.has(r.id) ? " open" : ""}${LOG.cmpFrom === r.id ? " cfrom" : ""}" data-run-id="${r.id}">${cell(day === "Today" ? t : `${day}, ${t.slice(0, 5)}`)}
    <div class="two">${tag(r.method, MCOLOR[r.method] || "#a1a1aa")}${cell(r.route, r.path)}</div>
    ${kindOf(r.input_label, r.input || (r.path !== r.route ? r.path : ""))}
    ${r.status ? tag(r.status, STATUS(r.status)) : none()}
    ${r.stopped ? cell("Stopped") : kindOf(r.output_label, r.output)}
    ${pills([...errs].sort((a, b) => b[1] - a[1]).map(([n]) => [n, 0]), (n) => (errs.get(n) ? "#f87171" : "#a1a1aa"))}
    ${pills(r.external.map((x) => [place(x), x.count]), () => "#fbbf24")}
    <div class="num2"><b>${ms(r.duration_us / 1000)}</b></div><span></span>
    <div class="ogo"><button data-cmp="${r.id}" class="${LOG.cmpFrom === r.id ? "on" : ""}">${LOG.cmpFrom === r.id ? "Cancel" : LOG.cmpFrom ? "Compare with" : "Compare"}</button></div></div>`;
}
function json(text) {            // JSON laid out and coloured, a long line continuing under its own start; any other text as it is
  let d; try { d = JSON.parse(text); } catch { return esc(text); }
  const colour = (line) => line.split(/("(?:[^"\\]|\\.)*"(?:: )?)/).map((t, i) => (i % 2 ? (t.endsWith(": ") ? `<span class="jk">${esc(t.slice(0, -2))}</span>: ` : `<span class="js">${esc(t)}</span>`)
    : esc(t).replace(/-?\d[\d.eE+-]*|true|false|null/g, (x) => `<span class="${/\d/.test(x) ? "jn" : "jb"}">${x}</span>`))).join("");
  return JSON.stringify(d, null, 2).split("\n").map((l) => `<span class="jl" style="--d:${l.search(/\S/)}">${colour(l)}</span>`).join("");
}
const VERB = { input: ["receives", "#60a5fa"], output: ["returns", "#34d399"], refused: ["refuses", "#fb923c"], raised: ["fails with", "#f87171"], caught: ["handles", "#a1a1aa"], external: ["calls outside", "#fbbf24"], call: ["calls", "#f472b6"] };
const TYPE = { str: "text", int: "number", float: "number", bool: "true or false", null: "null", absent: "sometimes missing", object: "object", "object{}": "empty object", missing: "missing" };
function learned(d) {            // [{who, verb, list: [[name, what it is]]}]: what the code did not say, one line for each
  const short = (q) => `${q.split("<locals>.").pop()}()`, groups = new Map();
  for (const f of d.new) {
    const who = f.qualname ? short(f.qualname) : `${d.run.method} ${d.run.route}`, k = [f.file, f.qualname, f.kind, f.number >= 300 && f.kind === "output" ? f.number : ""].join(), [verb, c] = VERB[f.kind];
    const x = groups.get(k) || groups.set(k, { key: (f.file || "") + (f.qualname || ""), who, verb: f.kind === "output" && f.number >= 300 ? `returns (${f.number})` : verb, c, unit: { call: "functions", external: "addresses", raised: "errors", caught: "errors" }[f.kind] || "fields", data: f.kind === "input" || f.kind === "output", list: [], at: new Map() }).get(k);
    if (x.data) { const p = spot(f).replace(/^(return|response|body|query)(?=$|[.[{])\.?/, ""); (x.at.get(p) || x.at.set(p, []).get(p)).push(f.type); }
    else x.list.push(f.kind === "call" ? [short(f.callee), ""] : f.kind === "external" ? [place({ host: f.place, port: f.number }), ""] : f.kind === "refused" ? [f.place.replace(/^(body|query|path)\./, ""), TYPE[f.type] || f.type.replace(/_/g, " ")] : [f.type.split(".").pop() + (f.number ? ` ${f.number}` : ""), f.place === f.type ? "" : f.place]);
  }
  for (const x of groups.values()) for (const [p, types] of x.at) {
    const inside = [...x.at.keys()].some((q) => q !== p && (p === "" || q.startsWith(p + ".") || q.startsWith(p + "[") || q.startsWith(p + "{")));
    if (p.endsWith("[]") && x.at.get(p.slice(0, -2))?.some((t) => /^(list|tuple|set|frozenset)$/.test(t))) continue;      // told with its list
    const items = x.at.get(p + "[]"), word = (t) => (items && /^(list|tuple|set|frozenset)$/.test(t) ? `list of ${[...new Set(items.map((i) => TYPE[i] || i))].join(", ")}` : TYPE[t] || t), all = types.filter((t) => !(inside && !items && /^(object|list|tuple|set|map\[.*)$/.test(t)));
    if (all.length) x.list.push([p.replace(/^\[\]\.?/, "item ").replace(/\[\]/g, "").replace(/\{\}/g, ".*").trim(), [...new Set(all)].sort((a, b) => (a === "absent") - (b === "absent")).map((t) => (t === "null" && !p ? "nothing" : word(t))).join(" · ")]);
  }
  const order = [...new Set([...groups.values()].map((x) => x.key))];
  return [...groups.values()].filter((x) => x.list.length).sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key));
}
function runParts(d) {           // what the menu of a run shows, and the menu of one function in it
  const pre = (html, err) => `<pre class="val${err ? " err" : ""}">${html}</pre>`, named = (name, html) => `<div class="vl">${esc(name)}</div>${pre(html)}`, nothing = `<p class="none">Nothing</p>`;
  const step = Object.fromEntries(d.calls.map((c) => [c.step, c])), bare = (q) => `${q.replace(/\.<locals>/g, "")}()`, fn = (i) => (step[i] ? bare(step[i].qualname) : "");
  const R = d.run, news = learned(d);
  const errorRows = (list, at) => list.map((e) => {
      const k = `${R.id}:${at}e${e.no}`, what = errText(e);
      return row(esc(shortErr(e)), esc(what.split("\n")[0].slice(0, 160)), e.caught_step != null ? "Handled" : e.escaped ? "Not handled" : "Sent as answer", [], `fcall${e.caught_step != null ? "" : " bad"}" data-fcall="${k}`)
        + (LOG.calls.has(k) ? named("Message", esc(what)) + (e.statement ? named("Line", esc(e.statement)) : "") + (step[e.raised_step] ? named("Raised in", esc(fn(e.raised_step))) : "") + (e.caught_step != null ? named("Handled in", esc(fn(e.caught_step))) : "") : "");
    }).join("");
  const newRows = (list, at) => list.map((x, i) => {
      const k = `${R.id}:${at}n${i}`, line = (what, cls = "", tail = "") => `<div class="nrow ${cls}"${tail}><b>${esc(x.who)}</b><span style="--c:${x.c}">${x.verb}</span><div>${what}</div></div>`, say = ([n, t]) => `${n ? `<b>${esc(n)}</b> ` : ""}<em>${esc(t)}</em>`;
      return x.list.length <= 6 ? x.list.map((f) => line(say(f))).join("") : line(`<b>${x.list.length} ${x.unit}</b>`, "fcall", ` data-fcall="${k}"`) + (LOG.calls.has(k) ? x.list.map((f) => `<div class="nrow in"><b></b><span></span><div>${say(f)}</div></div>`).join("") : "");
    }).join("");
  const ofCall = (c) => {          // one function of the run: the same menu, for what happened in it
    const at = `${c.step}.`, errors = d.errors.filter((e) => e.raised_step === c.step || e.caught_step === c.step), out = d.external.filter((x) => x.step === c.step), calls = d.calls.filter((x) => x.parent_step === c.step), mine = news.filter((x) => x.key === c.file + c.qualname), sum = (l, f) => l.reduce((a, x) => a + f(x), 0);
    return menuBox("side", [["input", "Input"], ["output", "Returned"], ["errors", "Errors", errors.length], ["external", "External calls", sum(out, (x) => x.times)], ["calls", "Calls", calls.length], ["new", "New", sum(mine, (x) => x.list.length)]], {
      input: () => c.input.map((a) => named(a.name, esc(a.value))).join("") || nothing,
      output: () => (c.output != null ? pre(esc(c.output)) : c.items ? pair(["Stream", `${c.items} items`]) : nothing),
      errors: () => errorRows(errors, at),
      external: () => out.map((x) => pair([place(x), `× ${x.times}`])).join(""),
      calls: () => calls.map((x) => pair([shortFn(x.qualname), x.duration_us == null ? "Not finished" : ms(x.duration_us / 1000)])).join(""),
      new: () => newRows(mine, at),
    });
  };
  const show = {
    input() {                    // the values in the address, those after the ?, the body
      let x = null; try { x = JSON.parse(R.input); } catch { }
      const parts = [], names = R.route.split("/"), values = R.path.split("?")[0].split("/").slice(-names.length), at = names.flatMap((n, i) => (n[0] === "{" ? [[n.replace(/[{}]|:.*/g, ""), values[i]]] : []));
      if (at.length) parts.push(["Path", JSON.stringify(Object.fromEntries(at))]);
      if (x?.query) parts.push(["Query", JSON.stringify(x.query)]);
      if (x && "body" in x) parts.push(["Body", typeof x.body === "string" ? x.body : JSON.stringify(x.body)]); else if (R.input && !x?.query) parts.push(["Body", R.input]);
      return parts.length === 1 && parts[0][0] === "Body" ? pre(json(parts[0][1])) : parts.map(([n, t]) => named(n, json(t))).join("") || nothing;
    },
    output: () => (R.output ? pre(json(R.output)) : nothing),
    errors: () => errorRows(d.errors, ""),
    external: () => { const to = new Map(); for (const x of d.external) { const k = JSON.stringify([place(x), fn(x.step)]); to.set(k, (to.get(k) || 0) + x.times); }
      return [...to].map(([k, n]) => { const [a, f] = JSON.parse(k); return row(esc(a), esc(f), `× ${n}`); }).join(""); },
    graph: () => execGraph(d),
    new: () => newRows(news, ""),
  };
  const menu = [["input", "Input"], ["output", "Returned"], ["errors", "Errors", d.errors.length], ["external", "External calls", d.external.reduce((a, x) => a + x.times, 0)], ["graph", "Execution graph", d.calls.length], ["new", "New", news.reduce((a, x) => a + x.list.length, 0)]];
  return { menu, show, ofCall };
}
function renderRuns() {
  const chip = (k, t, n) => `<button class="ichip${LOG.only === k ? " on" : ""}" data-only="${k}">${t}${n == null ? "" : ` <b>${n.toLocaleString()}</b>`}</button>`, el = $("#runs"), y = el.scrollTop;
  const head = `<div class="runrow head">${["Time", "Route", "Input", "Status", "Returned", "Errors", "External calls", "Run time"].map((t) => `<div${t === "Run time" ? ` class="num2"` : ""}>${t}</div>`).join("")}<span></span><span></span></div>`;
  const rows = LOG.runs.map((r) => runRow(r) + (LOG.open.has(r.id) && LOG.full[r.id] ? runDetail(LOG.full[r.id]) : ""));
  const down = el.querySelector("[data-xside]")?.scrollTop || 0, sideKey = () => LOG.pick && [LOG.pick.run, LOG.pick.steps[LOG.pick.nth], LOG.tab.side].join();
  el.innerHTML = `<div class="ihead"><h2>Runs</h2>
      ${chip("", "All", LOG.total)}${chip("new", "New")}${chip("errors", "Errors")}${chip("external", "External")}
      ${routePick()}</div>
    ${rows.length ? `<div class="rtable">${head}
      ${rows.join("")}</div>` : `<div class="inone">${LOG.failed ? `Runs are not saved: ${esc(LOG.failed)}` : LOG.off ? "Runs are not saved." : "No runs."}</div>`}
    ${LOG.more ? `<button class="ichip rmore" data-more>Older runs</button>` : ""}${LOG.file ? `<div class="rfile">${esc(LOG.file)}</div>` : ""}`;
  el.scrollTop = y;
  el.querySelectorAll(".xg").forEach(place2);
  if (LOG.pick && box()) showIn(lookNode());
  const now = sideKey(), side = el.querySelector("[data-xside]"); if (side) { if (now === LOG.sideAt) side.scrollTop = down; LOG.sideAt = now; }
}
$("#runs").addEventListener("click", async (e) => {
  const cn = e.target.closest(".runfn [data-call]"); if (cn) { LOG.pick.nth = +cn.dataset.call; return renderRuns(); }
  if (e.target.closest(".runfn")) return;
  const g = e.target.closest("[data-steps]"); if (g) {
    const [run, steps] = g.dataset.steps.split(":"), list = steps.split(",").map(Number), again = LOG.pick?.run === +run && LOG.pick.steps[0] === list[0];
    LOG.pick = again ? null : { run: +run, steps: list, nth: 0 }; return renderRuns();
  }
  if (e.target.closest("[data-xclose]")) { LOG.pick = null; return renderRuns(); }
  const nth = e.target.closest("[data-nth]"); if (nth) { LOG.pick.nth = +nth.dataset.nth; return renderRuns(); }
  const z = e.target.closest("[data-xz]"), xg = e.target.closest(".xg"); if (z) return zoomKey(z, xg);
  if (xg) { if (!pulled && LOG.pick) { LOG.pick = null; renderRuns(); } return; }      // a click beside the cards closes the panel
  const on = e.target.closest("[data-only]"); if (on) { LOG.only = on.dataset.only; return loadRuns(); }
  if (e.target.closest("[data-more]")) return loadRuns(true);
  const m = e.target.closest("[data-tab]"); if (m) { const [id, k] = m.dataset.tab.split(":"); LOG.tab[id] = k; return renderRuns(); }
  const c = e.target.closest("[data-fcall]"); if (c) { const k = c.dataset.fcall; LOG.calls.has(k) ? LOG.calls.delete(k) : LOG.calls.add(k); return renderRuns(); }
  const cb = e.target.closest("[data-cmp]"); if (cb) { const id = +cb.dataset.cmp; if (LOG.cmpFrom && LOG.cmpFrom !== id) return startCompare(LOG.cmpFrom, id); LOG.cmpFrom = LOG.cmpFrom ? 0 : id; return renderRuns(); }
  const rr = e.target.closest("[data-run-id]"); if (!rr) return;
  const id = +rr.dataset.runId; if (LOG.cmpFrom) { if (id !== LOG.cmpFrom) return startCompare(LOG.cmpFrom, id); LOG.cmpFrom = 0; return renderRuns(); }      // picking the second run
  if (LOG.open.delete(id)) return renderRuns();
  LOG.full[id] ||= await fetch(`/api/saved?id=${id}`).then((x) => (x.ok ? x.json() : null)); if (LOG.full[id]) LOG.open.add(id); renderRuns();
});
// the route the runs are filtered by: a button, and the list it opens
function routePick() {
  const cur = LOG.routes.find((r) => r.id === LOG.route), total = LOG.routes.reduce((a, r) => a + r.runs, 0);
  const item = (id, label, n, method) => `<button class="rpi${id === LOG.route ? " on" : ""}" data-rsel="${id}" role="option" aria-selected="${id === LOG.route}">${method ? `<span class="tag" style="--c:${MCOLOR[method] || "#a1a1aa"}">${esc(method)}</span>` : ""}<span class="p">${esc(label)}</span><b>${n.toLocaleString()}</b></button>`;
  return `<div class="rpick${LOG.pickOpen ? " open" : ""}"><div class="rpbox"><button class="rpb" data-rpick aria-haspopup="listbox" aria-expanded="${!!LOG.pickOpen}">${cur ? `<span class="tag" style="--c:${MCOLOR[cur.method] || "#a1a1aa"}">${esc(cur.method)}</span>${esc(cur.path)}` : "All routes"}<svg class="chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button>
    ${LOG.pickOpen ? `<div class="rpmenu" role="listbox">${item(0, "All routes", total)}${LOG.routes.map((r) => item(r.id, r.path, r.runs, r.method)).join("")}</div>` : ""}</div></div>`;
}
$("#runs").addEventListener("click", (e) => {
  if (e.target.closest("[data-rpick]")) { LOG.pickOpen = !LOG.pickOpen; return renderRuns(); }
  const sel = e.target.closest("[data-rsel]"); if (sel) { LOG.pickOpen = false; if (+sel.dataset.rsel !== LOG.route) { LOG.route = +sel.dataset.rsel; return loadRuns(); } return renderRuns(); }
}, true);
document.addEventListener("pointerdown", (e) => { if (LOG.pickOpen && !e.target.closest(".rpick")) { LOG.pickOpen = false; renderRuns(); } });
addEventListener("keydown", (e) => { if (e.key !== "Escape" || !inRuns() || inCmp()) return; if (LOG.pickOpen) LOG.pickOpen = false; else if (LOG.cmpFrom) LOG.cmpFrom = 0; else return; renderRuns(); });

// ------------------------------------------------------------------ compare: two saved runs, each its graph and its panel, as in API
const CMP = { d: [], picks: [null, null] };
async function startCompare(a, b) {
  const [da, db] = await Promise.all([a, b].map(async (id) => (LOG.full[id] ||= await fetch(`/api/saved?id=${id}`).then((x) => (x.ok ? x.json() : null)))));
  if (!da || !db) return;
  Object.assign(CMP, { d: [da, db], picks: [null, null] }); LOG.cmpFrom = 0; for (const k in CAM) if (k[0] === "c") delete CAM[k];
  showCompare();
}
function showCompare() {
  closeSide(); current = null; apiMode = false; hideTip();
  document.body.classList.remove("api", "inv", "rv", "mv"); document.body.classList.add("ov", "cv");
  $('#topbar [data-view="compare"]').hidden = false;
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "compare"));
  renderCompare();
}
function setLook(h) {            // the panel worked on: the half under the pointer
  const p = CMP.picks[h], d = CMP.d[h]; LOOK.half = h; if (!p || !d) return;
  const run = savedRun(d); Object.assign(LOOK, { run, node: run.steps[p.steps[p.nth]]?.node, rid: d.run.id });
}
function renderCompare() {
  const el = $("#cmpv"), keep = [0, 1].map((h) => { const x = el.querySelector(`.chalf[data-half="${h}"] [data-xside]`); return x && [x.dataset.k, x.scrollTop]; });
  const head = (R) => { const [t, day] = at2(R.started_at); return `<header class="chead"><span class="tag" style="--c:${MCOLOR[R.method] || "#a1a1aa"}">${esc(R.method)}</span><span>${esc(R.route)}</span><span class="cm">${day === "Today" ? t : `${day}, ${t}`}</span>${R.status ? `<span class="tag" style="--c:${OSTAT(R.status)}">${R.status}</span>` : ""}${R.stopped ? `<span class="cm">Stopped</span>` : ""}<span class="cm">${ms(R.duration_us / 1000)}</span></header>`; };
  el.innerHTML = CMP.d.map((d, h) => `<section class="chalf" data-half="${h}">${head(d.run)}${execGraph(d, CMP.picks[h], `c${h}:${d.run.id}`)}</section>`).join("");
  el.querySelectorAll(".xg").forEach(place2);
  fillHalves(keep);
}
async function fillHalves(keep) {
  for (const h of [0, 1]) {
    if (!CMP.picks[h]) continue; setLook(h); const n = lookNode(); if (!n || !box()) continue;
    await showIn(n); setLook(h); fillRun(n);
    const x = $(`#cmpv .chalf[data-half="${h}"] [data-xside]`); if (x && keep[h]?.[0] === x.dataset.k) x.scrollTop = keep[h][1];
  }
}
for (const t of ["pointerover", "pointerdown"]) $("#cmpv").addEventListener(t, (e) => { const h = e.target.closest(".chalf"); if (h) setLook(+h.dataset.half); });
$("#cmpv").addEventListener("click", (e) => {
  const half = e.target.closest(".chalf"); if (!half) return; const h = +half.dataset.half;
  const cn = e.target.closest(".runfn [data-call]"); if (cn) { CMP.picks[h].nth = +cn.dataset.call; return renderCompare(); }
  if (e.target.closest(".runfn")) return;
  const g = e.target.closest("[data-steps]"); if (g) {
    const [run, steps] = g.dataset.steps.split(":"), list = steps.split(",").map(Number), again = CMP.picks[h]?.steps[0] === list[0];
    CMP.picks[h] = again ? null : { run: +run, steps: list, nth: 0 }; return renderCompare();
  }
  if (e.target.closest("[data-xclose]")) { CMP.picks[h] = null; return renderCompare(); }
  const z = e.target.closest("[data-xz]"), xg = e.target.closest(".xg"); if (z) return zoomKey(z, xg);
  if (xg && !pulled && CMP.picks[h]) { CMP.picks[h] = null; renderCompare(); }      // a click beside the cards closes the panel
});

// ------------------------------------------------------------------ map: what all the runs of a route proved, each function once
const MAP = { route: "", from: null, data: null, raw: "", pick: null, full: null, timer: 0 };
async function showMap() {
  closeSide(); current = null; apiMode = false;
  document.body.classList.remove("api", "inv", "rv", "cv"); document.body.classList.add("ov", "mv");
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "map"));
  await loadApi();
  MAP.data ||= await fetch("/api/known?route=0").then((x) => (x.ok ? x.json() : null)).catch(() => null) || { routes: [], functions: [], calls: [] };
  const name = (r) => `${r.method} ${r.full_path}`, last = API.routes.find((r) => r.id === apiRoute);
  if (last && MAP.from !== apiRoute) { MAP.from = apiRoute; if (MAP.route !== name(last)) Object.assign(MAP, { route: name(last), pick: null }); }      // the route last used in API
  if (!MAP.route && API.routes.length) { const all = groupsOf(API.routes).shownGroups.flatMap(([, l]) => l); MAP.route = name(all.find((r) => MAP.data.routes.some((x) => `${x.method} ${x.path}` === name(r))) || all[0]); }      // in the order of the list
  await loadMap(); clearInterval(MAP.timer);
  MAP.timer = setInterval(() => { if (!document.body.classList.contains("mv")) return clearInterval(MAP.timer); if (!document.hidden && !pull) loadMap(true); }, 2000);
}
async function loadMap(quiet) {
  const at = MAP.route, find = (d) => d?.routes.find((r) => `${r.method} ${r.path}` === at)?.id, get = (id) => fetch(`/api/known?route=${id}`).then((x) => (x.ok ? x.text() : "")).catch(() => null);
  let id = find(MAP.data), raw = await get(id || 0);
  if (raw && !id && (id = find(JSON.parse(raw)))) raw = await get(id);      // its first run has just come in
  if (raw == null || at !== MAP.route || (quiet && raw === MAP.raw)) return;
  MAP.raw = raw; MAP.data = raw ? JSON.parse(raw) : { routes: [], functions: [], calls: [] };
  if (!id) Object.assign(MAP.data, { functions: [], calls: [] });      // never called
  if (MAP.pick && quiet) await loadPick(); renderMap();
}
async function loadPick() {
  const f = MAP.data.functions.find((f) => f.id === MAP.pick?.fn), db = MAP.data.routes.find((r) => `${r.method} ${r.path}` === MAP.route)?.id || 0;
  MAP.full = f ? await fetch(`/api/function?id=${f.id}&route=${db}`).then((x) => (x.ok ? x.json() : null)).catch(() => null) : null;
}
// A layered drawing of a directed graph (Sugiyama's method): ids, links [{a, b}] -> {at: id -> {col, y}, bends: link -> [{col, y}], crossings}
// 1. cycles: the links that close one are found by a depth-first search and set aside                O(V + E)
// 2. columns: the longest way from a start, so that every other link goes from left to right         O(V + E)
// 3. a link over several columns holds a thin place in each, so it goes around the cards
// 4. order in a column: near the neighbours (barycentre), back and forth; the order with the fewest crossings, counted with a Fenwick tree, O(E log V), is kept
// 5. height: as near as possible to the neighbours without overlap: the exact least-squares answer, by pool adjacent violators, O(V)
function layered(ids, links, { start = () => 0, high = 62, thin = 20 } = {}) {
  const n = ids.length, ix = new Map(ids.map((id, i) => [id, i])), out = ids.map(() => []), deg = new Array(n).fill(0), bends = new Map();
  for (const l of links) { const a = ix.get(l.a), b = ix.get(l.b); if (a !== b) { out[a].push({ b, l }); deg[b]++; } }
  const state = new Uint8Array(n), post = [], back = new Set(), roots = [...Array(n).keys()].sort((x, y) => !!deg[x] - !!deg[y]);
  for (const r of roots) { if (state[r]) continue; state[r] = 1; const st = [[r, 0]];
    while (st.length) { const t = st[st.length - 1], e = out[t[0]][t[1]++];
      if (!e) { state[t[0]] = 2; post.push(t[0]); st.pop(); } else if (state[e.b] === 1) back.add(e.l); else if (!state[e.b]) { state[e.b] = 1; st.push([e.b, 0]); } } }
  const col = ids.map((id) => start(id)); for (let i = n - 1; i >= 0; i--) for (const e of out[post[i]]) if (!back.has(e.l)) col[e.b] = Math.max(col[e.b], col[post[i]] + 1);
  const cols = [], up = [], down = [], size = [], place = (i, c, s) => { (cols[c] ||= []).push(i); up[i] = []; down[i] = []; size[i] = s; };
  ids.forEach((_, i) => place(i, col[i], high)); let m = n; const edge = (a, b) => { down[a].push(b); up[b].push(a); };
  for (let a = 0; a < n; a++) for (const { b, l } of out[a]) { if (back.has(l)) continue; let from = a; const way = [];
    for (let c = col[a] + 1; c < col[b]; c++) { place(m, c, thin); col[m] = c; edge(from, m); way.push(m); from = m++; }
    edge(from, b); if (way.length) bends.set(l, way); }
  for (let c = 0; c < cols.length; c++) cols[c] ||= [];
  const pos = new Float64Array(m), index = (c) => cols[c].forEach((v, i) => (pos[v] = i)); cols.forEach((_, c) => index(c));
  const crossings = () => { let sum = 0;
    for (let c = 1; c < cols.length; c++) { const w = cols[c].length, tree = new Int32Array(w + 1); let seen = 0;
      for (const v of cols[c - 1]) { const t = down[v].map((b) => pos[b]); for (const p of t) { let s = 0; for (let i = p + 1; i; i -= i & -i) s += tree[i]; sum += seen - s; } for (const p of t) for (let i = p + 1; i <= w; i += i & -i) tree[i]++; seen += t.length; } }
    return sum; };
  let best = crossings(), kept = cols.map((c) => [...c]);
  for (let round = 0, idle = 0; best && round < 30 && idle < 6; round++, idle++) { const fwd = round % 2 === 0;
    for (let k = 1; k < cols.length; k++) { const c = fwd ? k : cols.length - 1 - k, near = fwd ? up : down, key = new Map(cols[c].map((v) => [v, near[v].length ? near[v].reduce((s, x) => s + pos[x], 0) / near[v].length : pos[v]]));
      cols[c].sort((x, y) => key.get(x) - key.get(y) || pos[x] - pos[y]); index(c); }
    const now = crossings(); if (now < best) { best = now; kept = cols.map((c) => [...c]); idle = 0; } }
  kept.forEach((c, i) => { cols[i] = c; });
  const y = new Float64Array(m); for (const c of cols) { let t = 0; for (const v of c) { y[v] = t + size[v] / 2; t += size[v]; } }
  const settle = (c, want) => { const off = [], pools = []; let t = 0;
    cols[c].forEach((v, i) => { if (i) t += (size[cols[c][i - 1]] + size[v]) / 2; off.push(t); const w = v < n ? 1 : 2; let p = { sum: (want(v) - t) * w, w, n: 1 };      // a bend weighs more: long links stay straight
      while (pools.length && pools[pools.length - 1].sum / pools[pools.length - 1].w > p.sum / p.w) { const q = pools.pop(); p = { sum: p.sum + q.sum, w: p.w + q.w, n: p.n + q.n }; } pools.push(p); });
    let i = 0; for (const p of pools) for (let k = 0; k < p.n; k++, i++) y[cols[c][i]] = p.sum / p.w + off[i]; };
  for (let round = 0; round < 9; round++) for (let k = 0; k < cols.length; k++) { const c = round % 2 ? cols.length - 1 - k : k, near = round % 2 ? down : up, both = round === 8;
    settle(c, (v) => { const t = both ? up[v].concat(down[v]) : near[v]; return t.length ? t.reduce((s, x) => s + y[x], 0) / t.length : y[v]; }); }
  const top = y.reduce((s, v, i) => Math.min(s, v - size[i] / 2), Infinity), spot = (i) => ({ col: col[i], y: y[i] - top });
  return { at: new Map(ids.map((id, i) => [id, spot(i)])), bends: new Map([...bends].map(([l, w]) => [l, w.map(spot)])), crossings: best, back };
}
// The map is the union of the graphs of all runs: a function is known by its file and name, a link by its two ends, so a run only adds what is missing.
function mapGraph() {            // {nodes: id -> card, links: "a>b" -> {a, b}}
  const nodes = new Map(), links = new Map(), D = MAP.data, idOf = {}, route = API.routes.find((r) => `${r.method} ${r.full_path}` === MAP.route), used = new Set();
  if (route) nodes.set(route.id, { id: route.id, route: N[route.id].name });
  for (const f of D.functions) {
    const name = f.qualname.split(".").pop(), own = nodeOf({ file: f.file, line: f.line, name }), id = idOf[f.id] = own && !used.has(own) ? own : `f${f.id}`; used.add(id);
    nodes.set(id, { id, fn: f, name, full: f.qualname.split("<locals>.").pop(), file: f.file });
  }
  const link = (a, b) => { const k = `${a}>${b}`; if (!links.has(k)) links.set(k, { a, b }); };
  for (const c of D.calls) {
    let a = c.route ? route?.id : idOf[c.a]; const b = idOf[c.b]; if (!a || !b) continue;
    if (c.old && !linkFor(a, b)) continue;                     // seen before the caller was changed, and no longer in its code
    if (c.via) { const box = `via:${a}:${c.via}`; nodes.set(box, { id: box, lib: c.via }); link(a, box); a = box; }
    link(a, b);
  }
  const list = [...links.values()], g = layered([...nodes.keys()], list, { start: (id) => (nodes.get(id).route ? 0 : 1), high: XH + 18, thin: 20 });
  for (const n of nodes.values()) { const at = g.at.get(n.id); n.x = at.col * (XW + 74); n.y = at.y - XH / 2 + 8; }
  for (const l of list) { l.bends = (g.bends.get(l) || []).map((p) => ({ x: p.col * (XW + 74), y: p.y + 8 })); }
  return { nodes, links };
}
function mapPanel(g) {          // one function, from every run of the route: the dashboard's tiles and cards, for it alone
  const n = g.nodes.get(MAP.pick.id), d = MAP.full; if (!n || !d) return "";
  const st = d.stats || {}, k = `f${d.id}`, groups = learned({ run: {}, new: d.facts }), of = (verb) => groups.filter((x) => x.verb === verb).flatMap((x) => x.list), fmt = (x) => (x || 0).toLocaleString();
  const merge = (list) => { const m = new Map(); for (const [a, t] of list) { const s = m.get(a) || m.set(a, new Set()).get(a); if (t) t.split(" · ").forEach((x) => s.add(x)); } return [...m].map(([a, s]) => [a, [...s].join(" · ")]); };
  const ins = merge(of("receives")), outs = merge(of("returns")), idOf = (name) => [...g.nodes.values()].find((x) => x.name && `${x.name}()` === name)?.id;
  const calls = [...new Set(of("calls").map((x) => x[0]))], callers = [...new Set(d.callers.map((c) => (c.qualname ? shortFn(c.qualname) : `${c.method} ${c.route}`)))];
  const more = (MAP.more ||= new Set());
  // a card as on the overview: title, count, and "All" when the list is longer than what it shows
  const card = (key, title, count, rows, max = 5) => {
    if (!rows.length) return ""; const all = more.has(key), long = rows.length > max;
    return `<section class="mcard"><div class="mch"><h4>${title}${count == null ? "" : `<span>${fmt(count)}</span>`}</h4>${long ? `<button class="omore" data-mmore="${key}">${all ? "Less" : "All"}</button>` : ""}</div>${(long && !all ? rows.slice(0, max) : rows).join("")}</section>`;
  };
  const tile = (label, value, cls = "") => `<div class="mtile ${cls}"><span>${label}</span><b>${value}</b></div>`;
  const tiles = `<div class="mtiles">${tile("Calls", fmt(st.calls))}${tile("Raised", fmt(st.raised), st.raised ? "bad" : "")}${tile("Median time", st.median_us == null ? "–" : ms(st.median_us / 1000))}${tile("Last call", st.last_at ? ago(st.last_at) : "–")}</div>`;
  const last = (st.last || []).filter((t) => t[2] != null), us = last.map((t) => t[2]), lo = Math.max(1, Math.min(...us)), hi = Math.max(...us), hgt = (v) => (hi > lo ? 3 + ((Math.log(Math.max(v, 1)) - Math.log(lo)) / (Math.log(hi) - Math.log(lo))) * 21 : 12);
  const times = last.length ? `<section class="mcard"><div class="mch"><h4>Time<span>${last.length}</span></h4></div><svg class="mstrip" viewBox="0 0 ${Math.max(60, last.length) * 5} 24" preserveAspectRatio="xMinYMax meet">${last.map(([run, step, v, bad], i) => `<rect data-mrun="${run}:${step}" x="${i * 5}" y="${24 - hgt(v)}" width="3" height="${hgt(v)}" rx="1" class="${bad ? "f" : ""}"><title>${esc(`${ms(v / 1000)}${bad ? " · raised" : ""}`)}</title></rect>`).join("")}</svg></section>` : "";
  const fields = (key, list) => {      // an argument; its fields under it once it is clicked
    const tops = new Map(); for (const [a, t] of list) { const top = (a || "").split(/[.[]/)[0]; (tops.get(top) || tops.set(top, []).get(top)).push([a, t]); }
    return [...tops].map(([top, xs]) => {
      const own = xs.find(([a]) => (a || "") === top), kids = xs.filter((x) => x !== own), id = `${key}:${top}`, open = more.has(id);
      const line = (name, type, extra = "") => `<div class="mfd${extra}"><code>${esc(name || "value")}</code><em>${esc(type || "–")}</em></div>`;
      if (!kids.length) return line(top, own?.[1]);
      return `<div class="mfd fold${open ? " on" : ""}" data-mmore="${esc(id)}"><code>${esc(top || "value")}</code><em>${own?.[1] ? `${esc(own[1])} · ` : ""}${kids.length} field${kids.length === 1 ? "" : "s"}</em></div>`
        + (open ? kids.map(([a, t]) => line(a.slice(top.length).replace(/^\./, ""), t, " kid")).join("") : "");
    });
  };
  const fn = (x) => { const id = idOf(x); return `<div class="mfd${id ? " go" : ""}"${id ? ` data-mgo="${esc(id)}"` : ""}><code>${esc(x)}</code></div>`; };
  const most = Math.max(1, ...d.external.map((x) => x.count)), emost = Math.max(1, ...d.errors.map((e) => e.n));
  const bar = (v, max, c) => `<div class="obar"><i style="width:${(100 * v) / max}%;--c:${c}"></i></div>`;
  const ext = d.external.map((x) => `<div class="obl"><div class="lbl">${otag(place(x), "#f59e0b")}</div>${bar(x.count, most, "#f59e0b")}<span class="n">${fmt(x.count)}</span></div>`);
  const errs = d.errors.flatMap((e, i) => { const at = `${k}:e${i}`;
    return [`<div class="obl" data-fcall="${at}"><div class="lbl"><b class="ec"${e.caught ? ` style="color:var(--muted)"` : ""}>${esc(shortErr(e))}</b><small>${e.caught ? "handled" : e.escaped ? "not handled" : "sent as answer"}</small></div>${bar(e.n, emost, e.caught ? "#a1a1aa" : "#ef4444")}<span class="n">${fmt(e.n)}</span></div>`
      + (LOG.calls.has(at) ? `<div class="mdet">${named2("Message", errText(e))}${e.statement ? named2("Line", e.statement) : ""}${e.handler ? named2("Handled in", shortFn(e.handler)) : ""}</div>` : "")]; });
  const runs = d.recent.map((c) => `<div class="mrun" data-mrun="${c.run_id}:${c.step}"><span>${esc(dayTime(c.at))}</span>${c.exception ? `<b class="ec">${esc(shortErr(c))}</b>` : `<small>${esc(`${c.method} ${c.route}`)}</small>`}<span class="n">${c.duration_us == null ? "–" : ms(c.duration_us / 1000)}</span></div>`);
  const outRows = fields("out", outs); if (!outRows.length && d.items) outRows.push(`<div class="mfd"><code>value</code><em>stream</em></div>`);
  return `<aside class="xside mpanel" data-xside><header><i style="--c:${st.raised ? "#ef4444" : "#3b82f6"}"></i><div><h5>${esc(n.full)}()</h5><small>${esc(n.file)}</small></div><button class="btn icon" data-xclose title="Close"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></header>
    ${tiles}${times}${card("in", "Receives", null, fields("in", ins))}${card("out", "Returns", null, outRows)}
    ${card("calls", "Calls", calls.length, calls.map(fn))}${card("callers", "Called by", callers.length, callers.map(fn))}
    ${card("ext", "External calls", d.external.reduce((a, x) => a + x.count, 0), ext)}${card("err", "Errors", d.errors.reduce((a, e) => a + e.n, 0), errs)}
    ${card("runs", "Last calls", null, runs)}</aside>`;
}
const named2 = (n, t, err) => `<div class="vl">${esc(n)}</div><pre class="val${err ? " err" : ""}">${esc(t)}</pre>`;
function renderMap() {
  const el = $("#mapv"), g = mapGraph(), ran = MAP.data.routes.some((r) => `${r.method} ${r.path}` === MAP.route), down = el.querySelector("[data-xside]")?.scrollTop || 0, key = `${MAP.pick?.id}:${LOG.tab.map}`, W = Math.max(0, ...[...g.nodes.values()].map((n) => n.x)) + XW + 24, H = Math.max(0, ...[...g.nodes.values()].map((n) => n.y)) + XH + 12;
  const box = (n) => {
    const at = `style="left:${n.x}px;top:${n.y}px;width:${XW}px;height:${XH}px"`;
    if (n.route) return `<div class="card pill file" ${at}><span class="nm">${esc(n.route)}</span></div>`;
    if (n.lib) return `<div class="card libbox" ${at}><svg viewBox="0 0 24 24"><path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/></svg><span class="lt"><em>library</em><b>${esc(n.lib)}</b></span></div>`;
    const f = n.fn, nets = [...new Set((f?.external || []).map(place))], errs = [...new Set((f?.errors || []).map(shortErr))];
    return `<div class="card pill${MAP.pick?.id === n.id ? " sel" : ""}" data-mid="${esc(n.id)}" title="${esc(`${n.full}()\n${n.file}`)}" data-t="${f ? `${f.runs.toLocaleString()} run${f.runs === 1 ? "" : "s"}` : ""}" ${at}>${nets.length ? `<span class="ext">${esc(nets[0])}${nets.length > 1 ? ` +${nets.length - 1}` : ""}</span>` : ""}${errs.length ? `<span class="erx" title="${esc(errs.join(", "))}">${esc(errs[0])}${errs.length > 1 ? ` +${errs.length - 1}` : ""}</span>` : ""}<span class="nm">${esc(n.name)}()</span></div>`;
  };
  const curve = (l) => {
    const a = g.nodes.get(l.a), b = g.nodes.get(l.b), y0 = a.y + XH / 2, y1 = b.y + XH / 2;
    if (a === b) return `<path d="M${a.x + XW - 30},${a.y} c0,-18 -46,-18 -46,-6"/><path class="head" d="M${a.x + XW - 76},${a.y} l-4,-7 l8,0 z"/>`;
    if (b.x > a.x) { let d = `M${a.x + XW},${y0}`, x = a.x + XW, y = y0; for (const p of [...l.bends, { x: b.x, y: y1 }]) { d += ` C${x + 37},${y} ${p.x - 37},${p.y} ${p.x - (p.y === y1 && p.x === b.x ? 6 : 0)},${p.y}`; x = p.x; y = p.y; if (x < b.x) d += ` H${x += XW}`; } return `<path d="${d}"/><path class="head" d="M${b.x},${y1} l-7,-4 l0,8 z"/>`; }
    const r = b.x + XW, x0 = a.x === b.x ? a.x + XW : a.x, m = a.x === b.x ? 52 : -40;      // back, or within a column: into the right side
    return `<path d="M${x0},${y0} C${x0 + m},${y0} ${r + 52},${y1} ${r + 6},${y1}"/><path class="head" d="M${r},${y1} l7,-4 l0,8 z"/>`;
  };
  const row = (r) => `<div class="rr${`${r.method} ${r.full_path}` === MAP.route ? " sel" : ""}" data-mroute="${esc(`${r.method} ${r.full_path}`)}"><span class="mth" style="--c:${MCOLOR[r.method] || "#a1a1aa"}">${esc(r.method)}</span><span class="rp"><b>${esc(r.full_path || "?")}</b><span>${esc(r.file.split("/").pop())}</span></span></div>`, left = el.querySelector(".mside")?.scrollTop || 0;
  el.innerHTML = `<aside class="mside"><h2>Map</h2>${grouped(API.routes, row)}</aside><div class="mmain"><div class="marea">${ran ? "" : `<div class="inone">No runs.</div>`}<div class="xrow"${ran ? "" : " hidden"}><div class="xg" data-xg="map:${esc(MAP.route)}" data-w="${W}" data-h="${H}"><div class="xw" style="width:${W}px;height:${H}px"><svg width="${W}" height="${H}">${[...g.links.values()].map(curve).join("")}</svg>${[...g.nodes.values()].map(box).join("")}</div>${XCTL}</div>${MAP.pick ? mapPanel(g) : ""}</div></div></div>`;
  el.querySelector(".mside").scrollTop = left;
  el.querySelectorAll(".xg").forEach(place2);
  const side = el.querySelector("[data-xside]"); if (side && key === MAP.sideAt) side.scrollTop = down; MAP.sideAt = key;
}
$("#mapv").addEventListener("click", async (e) => {
  const z = e.target.closest("[data-xz]"), x = e.target.closest(".xg"); if (z) return zoomKey(z, x);
  const ms_ = e.target.closest("[data-msec]"); if (ms_) { const f = (MAP.fold ||= new Map()), on = ms_.getAttribute("aria-expanded") === "true"; f.set(ms_.dataset.msec, !on); return renderMap(); }
  const go = e.target.closest("[data-mgo]"); if (go) { MAP.pick = { id: go.dataset.mgo, fn: mapGraph().nodes.get(go.dataset.mgo)?.fn?.id }; await loadPick(); return renderMap(); }
  const mm = e.target.closest("[data-mmore]"); if (mm) { const m = (MAP.more ||= new Set()), key = mm.dataset.mmore; m.has(key) ? m.delete(key) : m.add(key); return renderMap(); }
  const mr = e.target.closest("[data-mrun]"); if (mr) return goRuns("", 0, ...mr.dataset.mrun.split(":").map(Number));
  const rt = e.target.closest("[data-mroute]"); if (rt) { if (rt.dataset.mroute !== MAP.route) { Object.assign(MAP, { route: rt.dataset.mroute, pick: null }); loadMap(); } return; }
  const m = e.target.closest("[data-tab]"); if (m) { LOG.tab.map = m.dataset.tab.split(":")[1]; return renderMap(); }
  const c = e.target.closest("[data-fcall]"); if (c) { const k = c.dataset.fcall; LOG.calls.delete(k) || LOG.calls.add(k); return renderMap(); }
  const n = e.target.closest("[data-mid]"); if (n) {
    const id = n.dataset.mid; if (MAP.pick?.id === id) { MAP.pick = null; return renderMap(); }
    MAP.pick = { id, fn: mapGraph().nodes.get(id)?.fn?.id }; await loadPick(); return renderMap();
  }
  if (e.target.closest("[data-xclose]") || (x && !pulled && MAP.pick)) { MAP.pick = null; renderMap(); }
});

// ------------------------------------------------------------------ navigation
await loadApi();
renderFlow(); keepOverview();
