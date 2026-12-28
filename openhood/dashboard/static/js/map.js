// Map page.
import { $, METHOD_COLOUR, ZOOM_BUTTONS, colourTag, esc } from "./html.js";
import { layered } from "./layered.js";
import { api, grouped, groupsOf } from "./routes.js";
import { namedValue, newFacts } from "./run_details.js";
import { goRuns } from "./runs.js";
import { NODE_HEIGHT, NODE_WIDTH, graphDrag, graphMoved, placeGraph, zoomKey } from "./saved_graph.js";
import { ask } from "./server.js";
import { closeSide } from "./side_panel.js";
import { cardsById, runsPage, state } from "./state.js";
import { dayTime, errText, ms, place, refreshAges, shortErr, shortFn, since } from "./words.js";

export const mapPage = {
  route: "",
  from: null,
  data: null,
  raw: "",
  pick: null,
  full: null,
  timer: 0,
  shown: null,
  day: "",
}; // shown: the route of the map on the page

export async function showMap() {
  closeSide();
  state.card = null;
  document.body.classList.remove("api", "inv", "rv", "cv");
  document.body.classList.add("ov", "mv");
  document.querySelectorAll("#topbar [data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === "map"));
  mapPage.data ||= (await ask("/api/known?route=0")) || { routes: [], functions: [], calls: [] };
  const name = (route) => `${route.method} ${route.full_path}`,
    last = api.routes.find((route) => route.id === state.route);
  if (last && mapPage.from !== state.route) {
    mapPage.from = state.route;
    if (mapPage.route !== name(last)) Object.assign(mapPage, { route: name(last), pick: null });
  } // the route last used in API
  if (!mapPage.route && api.routes.length) {
    const all = groupsOf(api.routes).shownGroups.flatMap(([, l]) => l);
    mapPage.route = name(
      all.find((route) => mapPage.data.routes.some((x) => `${x.method} ${x.path}` === name(route))) || all[0],
    );
  } // in the order of the list
  await loadMap();
  clearInterval(mapPage.timer);
  mapPage.timer = setInterval(() => {
    if (!document.body.classList.contains("mv")) return clearInterval(mapPage.timer);
    if (!document.hidden && !graphDrag) loadMap(true);
    refreshAges();
  }, 2000);
}

async function loadMap(quiet) {
  const asked = mapPage.route,
    find = (d) => d?.routes.find((route) => `${route.method} ${route.path}` === asked)?.id,
    get = (id) =>
      fetch(`/api/known?route=${id}`)
        .then((answer) => (answer.ok ? answer.text() : ""))
        .catch(() => null);
  let id = find(mapPage.data),
    raw = await get(id || 0);
  if (raw && !id && (id = find(JSON.parse(raw)))) raw = await get(id); // its first run has just come in
  if (asked !== mapPage.route) return;
  if (raw == null) {
    if (!quiet) {
      mapPage.route = mapPage.shown || asked;
      renderMap();
    }
    return;
  } // the app does not answer: the map that was there stays
  const day = new Date().toDateString();
  if (quiet && raw === mapPage.raw && day === mapPage.day) return;
  Object.assign(mapPage, { raw, day, shown: asked });
  mapPage.data = raw ? JSON.parse(raw) : { routes: [], functions: [], calls: [] };
  if (!id) Object.assign(mapPage.data, { functions: [], calls: [] }); // never called
  if (mapPage.pick) mapPage.full = await functionOnMap(mapPage.pick.fn);
  renderMap();
}

async function openPick(id) {
  // its panel, once it is read
  const route = mapPage.route,
    asked = (mapPage.asked = {}),
    fn = mapGraph().nodes.get(id)?.fn?.id,
    full = await functionOnMap(fn);
  if (full && mapPage.asked === asked && mapPage.route === route) {
    Object.assign(mapPage, { pick: { id, fn }, full });
    renderMap();
  }
}

async function functionOnMap(id) {
  const found = mapPage.data.functions.find((found) => found.id === id),
    routeId = mapPage.data.routes.find((r) => `${r.method} ${r.path}` === mapPage.route)?.id || 0;
  return found ? ask(`/api/function?id=${found.id}&route=${routeId}`) : null;
}

// The map is the union of the graphs of all runs: a function is known by its file and name, a link by its two ends, so a run only adds what is missing.
function mapGraph() {
  // {nodes: id -> card, links: "a>b" -> {a, b}}
  const nodes = new Map(),
    links = new Map(),
    known = mapPage.data,
    route = api.routes.find((r) => `${r.method} ${r.full_path}` === mapPage.route);
  if (route) nodes.set(route.id, { id: route.id, route: cardsById[route.id].name });
  // the calls the route still leads to: one made before its caller was changed is out until it is made again
  const from = new Map(),
    reached = new Set(),
    calls = [];
  for (const call of known.calls)
    if (!call.old) {
      const a = call.route ? "route" : call.a;
      (from.get(a) || from.set(a, []).get(a)).push(call);
    }
  for (const todo = ["route"]; todo.length; )
    for (const call of from.get(todo.pop()) || []) {
      calls.push(call);
      if (!reached.has(call.b)) {
        reached.add(call.b);
        todo.push(call.b);
      }
    }
  for (const f of known.functions) {
    if (!reached.has(f.id)) continue;
    const id = `f${f.id}`;
    nodes.set(id, {
      id,
      fn: f,
      name: f.qualname.split(".").pop(),
      full: f.qualname.split("<locals>.").pop(),
      file: f.file,
    });
  }
  const link = (a, b) => {
    const k = `${a}>${b}`;
    if (!links.has(k)) links.set(k, { a, b });
  };
  for (const call of calls) {
    let a = call.route ? route?.id : `f${call.a}`;
    const b = `f${call.b}`;
    if (!a || !nodes.has(b)) continue;
    if (call.via) {
      const box = `via:${a}:${call.via}`;
      nodes.set(box, { id: box, lib: call.via });
      link(a, box);
      a = box;
    }
    link(a, b);
  }
  const list = [...links.values()],
    places = layered([...nodes.keys()], list, {
      start: (id) => (nodes.get(id).route ? 0 : 1),
      high: NODE_HEIGHT + 18,
      thin: 20,
    });
  for (const node of nodes.values()) {
    const at = places.at.get(node.id);
    node.x = at.col * (NODE_WIDTH + 74);
    node.y = at.y - NODE_HEIGHT / 2 + 8;
  }
  for (const arrow of list) {
    arrow.bends = (places.bends.get(arrow) || []).map((bend) => ({ x: bend.col * (NODE_WIDTH + 74), y: bend.y + 8 }));
  }
  return { nodes, links };
}

function mapPanel(graph) {
  // one function, from every run of the route: the dashboard's tiles and cards, for it alone
  const opened = graph.nodes.get(mapPage.pick.id),
    details = mapPage.full;
  if (!opened || !details) return "";
  const stats = details.stats || {},
    k = `f${details.id}`,
    groups = newFacts({ run: {}, new: details.facts }),
    of = (verb) => groups.filter((x) => x.verb === verb).flatMap((x) => x.list),
    fmt = (x) => (x || 0).toLocaleString();
  const merge = (list) => {
    const m = new Map();
    for (const [a, t] of list) {
      const s = m.get(a) || m.set(a, new Set()).get(a);
      if (t) t.split(" · ").forEach((x) => s.add(x));
    }
    return [...m].map(([a, s]) => [a, [...s].join(" · ")]);
  };
  const ins = merge(of("receives")),
    outs = merge(of("returns"));
  const neighbours = (list) => [...new Map(list.map((x) => [x.id ?? x.name, x])).values()]; // one that is called directly and through a library: once
  const calls = neighbours(
      details.facts.filter((f) => f.kind === "call").map((f) => ({ id: f.callee_id, name: shortFn(f.callee) })),
    ),
    callers = neighbours(
      details.callers.map((c) => ({ id: c.id, name: c.qualname ? shortFn(c.qualname) : `${c.method} ${c.route}` })),
    );
  const more = (mapPage.more ||= new Set());
  // a card as on the overview: title, count, and "All" when the list is longer than what it shows
  const card = (key, title, count, rows, max = 5) => {
    if (!rows.length) return "";
    const all = more.has(key),
      long = rows.length > max;
    return `<section class="mcard"><div class="mch"><h4>${title}${count == null ? "" : `<span>${fmt(count)}</span>`}</h4>${long ? `<button class="omore" data-mmore="${key}">${all ? "Less" : "All"}</button>` : ""}</div>${(long && !all ? rows.slice(0, max) : rows).join("")}</section>`;
  };
  const tile = (label, value, cls = "") => `<div class="mtile ${cls}"><span>${label}</span><b>${value}</b></div>`;
  const tiles = `<div class="mtiles">${tile("Calls", fmt(stats.calls))}${tile("Raised", fmt(stats.raised), stats.raised ? "bad" : "")}${tile("Median time", stats.median_us == null ? "–" : ms(stats.median_us / 1000))}${tile("Last call", stats.last_at ? since(stats.last_at) : "–")}</div>`;
  const last = (stats.last || []).filter((t) => t[2] != null),
    us = last.map((t) => t[2]),
    lo = Math.max(1, Math.min(...us)),
    hi = Math.max(...us),
    hgt = (v) => (hi > lo ? 3 + ((Math.log(Math.max(v, 1)) - Math.log(lo)) / (Math.log(hi) - Math.log(lo))) * 21 : 12);
  const times = last.length
    ? `<section class="mcard"><div class="mch"><h4>Time<span>${last.length}</span></h4></div><svg class="mstrip" viewBox="0 0 ${Math.max(60, last.length) * 5} 24" preserveAspectRatio="xMinYMax meet">${last.map(([run, step, v, bad], i) => `<rect data-mrun="${run}:${step}" x="${i * 5}" y="${24 - hgt(v)}" width="3" height="${hgt(v)}" rx="1" class="${bad ? "f" : ""}"><title>${esc(`${ms(v / 1000)}${bad ? " · raised" : ""}`)}</title></rect>`).join("")}</svg></section>`
    : "";
  const fields = (key, list) => {
    // an argument; its fields under it once it is clicked
    const tops = new Map();
    for (const [a, t] of list) {
      const top = (a || "").split(/[.[]/)[0];
      (tops.get(top) || tops.set(top, []).get(top)).push([a, t]);
    }
    return [...tops].map(([top, xs]) => {
      const own = xs.find(([a]) => (a || "") === top),
        kids = xs.filter((x) => x !== own),
        id = `${key}:${top}`,
        open = more.has(id);
      const line = (name, type, extra = "") =>
        `<div class="mfd${extra}"><code>${esc(name || "value")}</code><em>${esc(type || "–")}</em></div>`;
      if (!kids.length) return line(top, own?.[1]);
      return (
        `<div class="mfd fold${open ? " on" : ""}" data-mmore="${esc(id)}"><code>${esc(top || "value")}</code><em>${own?.[1] ? `${esc(own[1])} · ` : ""}${kids.length} field${kids.length === 1 ? "" : "s"}</em></div>` +
        (open ? kids.map(([a, t]) => line(a.slice(top.length).replace(/^\./, ""), t, " kid")).join("") : "")
      );
    });
  };
  const fn = (x) => {
    const on = x.id && graph.nodes.has(`f${x.id}`);
    return `<div class="mfd${on ? " go" : ""}"${on ? ` data-mgo="f${x.id}"` : ""}><code>${esc(x.name)}</code></div>`;
  };
  const most = Math.max(1, ...details.external.map((x) => x.count)),
    emost = Math.max(1, ...details.errors.map((error) => error.n));
  const bar = (v, max, c) => `<div class="obar"><i style="width:${(100 * v) / max}%;--c:${c}"></i></div>`;
  const ext = details.external.map(
    (x) =>
      `<div class="obl"><div class="lbl">${colourTag(place(x), "#f59e0b")}</div>${bar(x.count, most, "#f59e0b")}<span class="n">${fmt(x.count)}</span></div>`,
  );
  const errs = details.errors.flatMap((error) => {
    const at = [k, error.exception, error.code, error.caught, error.statement].join(":"); // not its place: the order changes with the counts

    return [
      `<div class="obl" data-fcall="${esc(at)}"><div class="lbl"><b class="ec"${error.caught ? ` style="color:var(--muted)"` : ""}>${esc(shortErr(error))}</b><small>${error.caught ? "handled" : error.escaped ? "not handled" : "sent as answer"}</small></div>${bar(error.n, emost, error.caught ? "#a1a1aa" : "#ef4444")}<span class="n">${fmt(error.n)}</span></div>` +
        (runsPage.calls.has(at)
          ? `<div class="mdet">${namedValue("Message", errText(error))}${error.statement ? namedValue("Line", error.statement) : ""}${error.handler ? namedValue("Handled in", shortFn(error.handler)) : ""}</div>`
          : ""),
    ];
  });
  const runs = details.recent.map(
    (c) =>
      `<div class="mrun" data-mrun="${c.run_id}:${c.step}"><span>${esc(dayTime(c.at))}</span>${c.exception ? `<b class="ec">${esc(shortErr(c))}</b>` : `<small>${esc(`${c.method} ${c.route}`)}</small>`}<span class="n">${c.duration_us == null ? "–" : ms(c.duration_us / 1000)}</span></div>`,
  );
  const outRows = fields("out", outs);
  if (!outRows.length && details.items) outRows.push(`<div class="mfd"><code>value</code><em>stream</em></div>`);
  return `<aside class="xside mpanel" data-xside><header><i style="--c:${stats.raised ? "#ef4444" : "#3b82f6"}"></i><div><h5>${esc(opened.full)}()</h5><small>${esc(opened.file)}</small></div><button class="btn icon" data-xclose title="Close"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></header>
    ${tiles}${times}${card("in", "Receives", null, fields("in", ins))}${card("out", "Returns", null, outRows)}
    ${card("calls", "Calls", calls.length, calls.map(fn))}${card("callers", "Called by", callers.length, callers.map(fn))}
    ${card(
      "ext",
      "External calls",
      details.external.reduce((a, x) => a + x.count, 0),
      ext,
    )}${card(
      "err",
      "Errors",
      details.errors.reduce((a, error) => a + error.n, 0),
      errs,
    )}
    ${card("runs", "Last calls", null, runs)}</aside>`;
}

// the first name, and how many others: all of them under the pointer
const tagOf = (kind, names) =>
  names.length
    ? `<span class="${kind}" title="${esc(names.join(", "))}"><b>${esc(names[0])}</b>${names.length > 1 ? `<i>&nbsp;+${names.length - 1}</i>` : ""}</span>`
    : "";

function renderMap() {
  const el = $("#mapv"),
    graph = mapGraph(),
    ran = mapPage.data.routes.some((route) => `${route.method} ${route.path}` === mapPage.route),
    down = el.querySelector("[data-xside]")?.scrollTop || 0,
    key = `${mapPage.pick?.id}:${runsPage.tab.map}`,
    width = Math.max(0, ...[...graph.nodes.values()].map((node) => node.x)) + NODE_WIDTH + 24,
    height = Math.max(0, ...[...graph.nodes.values()].map((node) => node.y)) + NODE_HEIGHT + 12;
  const box = (node) => {
    const at = `style="left:${node.x}px;top:${node.y}px;width:${NODE_WIDTH}px;height:${NODE_HEIGHT}px"`;
    if (node.route) return `<div class="card pill file" ${at}><span class="nm">${esc(node.route)}</span></div>`;
    if (node.lib)
      return `<div class="card libbox" ${at}><svg viewBox="0 0 24 24"><path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/></svg><span class="lt"><em>library</em><b>${esc(node.lib)}</b></span></div>`;
    const f = node.fn,
      nets = [...new Set((f?.external || []).map(place))],
      errs = [...new Set((f?.errors || []).map(shortErr))];
    return `<div class="card pill${mapPage.pick?.id === node.id ? " sel" : ""}" data-mid="${esc(node.id)}" title="${esc(`${node.full}()\n${node.file}`)}" data-t="${f ? `${f.runs.toLocaleString()} run${f.runs === 1 ? "" : "s"}` : ""}" ${at}><span class="tags">${tagOf("ext", nets)}${tagOf("erx", errs)}</span><span class="nm">${esc(node.name)}()</span></div>`;
  };
  const curve = (link) => {
    const from = graph.nodes.get(link.a),
      to = graph.nodes.get(link.b),
      y0 = from.y + NODE_HEIGHT / 2,
      y1 = to.y + NODE_HEIGHT / 2;
    if (from === to)
      return `<path d="M${from.x + NODE_WIDTH - 30},${from.y} c0,-18 -46,-18 -46,-6"/><path class="head" d="M${from.x + NODE_WIDTH - 76},${from.y} l-4,-7 l8,0 z"/>`;
    if (to.x > from.x) {
      let path = `M${from.x + NODE_WIDTH},${y0}`,
        x = from.x + NODE_WIDTH,
        y = y0;
      for (const bend of [...link.bends, { x: to.x, y: y1 }]) {
        path += ` C${x + 37},${y} ${bend.x - 37},${bend.y} ${bend.x - (bend.y === y1 && bend.x === to.x ? 6 : 0)},${bend.y}`;
        x = bend.x;
        y = bend.y;
        if (x < to.x) path += ` H${(x += NODE_WIDTH)}`;
      }
      return `<path d="${path}"/><path class="head" d="M${to.x},${y1} l-7,-4 l0,8 z"/>`;
    }
    const route = to.x + NODE_WIDTH,
      x0 = from.x === to.x ? from.x + NODE_WIDTH : from.x,
      m = from.x === to.x ? 52 : -40; // back, or within a column: into the right side
    return `<path d="M${x0},${y0} C${x0 + m},${y0} ${route + 52},${y1} ${route + 6},${y1}"/><path class="head" d="M${route},${y1} l7,-4 l0,8 z"/>`;
  };
  const row = (route) =>
      `<div class="rr${`${route.method} ${route.full_path}` === mapPage.route ? " sel" : ""}" data-mroute="${esc(`${route.method} ${route.full_path}`)}"><span class="mth" style="--c:${METHOD_COLOUR[route.method] || "#a1a1aa"}">${esc(route.method)}</span><span class="rp"><b>${esc(route.full_path || "?")}</b><span>${esc(route.file.split("/").pop())}</span></span></div>`,
    left = el.querySelector(".mside")?.scrollTop || 0;
  el.innerHTML = `<aside class="mside"><h2>Map</h2>${grouped(api.routes, row)}</aside><div class="mmain"><div class="marea">${ran ? "" : `<div class="inone">${mapPage.shown ? "No runs." : "The app does not answer."}</div>`}<div class="xrow"${ran ? "" : " hidden"}><div class="xg" data-xg="map:${esc(mapPage.route)}" data-w="${width}" data-h="${height}"><div class="xw" style="width:${width}px;height:${height}px"><svg width="${width}" height="${height}">${[...graph.links.values()].map(curve).join("")}</svg>${[...graph.nodes.values()].map(box).join("")}</div>${ZOOM_BUTTONS}</div>${mapPage.pick ? mapPanel(graph) : ""}</div></div></div>`;
  el.querySelector(".mside").scrollTop = left;
  el.querySelectorAll(".xg").forEach(placeGraph);
  const side = el.querySelector("[data-xside]");
  if (side && key === mapPage.sideAt) side.scrollTop = down;
  mapPage.sideAt = key;
}

$("#mapv").addEventListener("click", async (e) => {
  const zoomButton = e.target.closest("[data-xz]"),
    graph = e.target.closest(".xg");
  if (zoomButton) return zoomKey(zoomButton, graph);

  const neighbour = e.target.closest("[data-mgo]");
  if (neighbour) return openPick(neighbour.dataset.mgo);
  const unfold = e.target.closest("[data-mmore]");
  if (unfold) {
    const m = (mapPage.more ||= new Set()),
      key = unfold.dataset.mmore;
    m.has(key) ? m.delete(key) : m.add(key);
    return renderMap();
  }
  const call = e.target.closest("[data-mrun]");
  if (call) return goRuns("", 0, ...call.dataset.mrun.split(":").map(Number));
  const line = e.target.closest("[data-mroute]");
  if (line) {
    if (line.dataset.mroute !== mapPage.route) {
      Object.assign(mapPage, { route: line.dataset.mroute, pick: null });
      loadMap();
    }
    return;
  }

  const error = e.target.closest("[data-fcall]");
  if (error) {
    const k = error.dataset.fcall;
    runsPage.calls.delete(k) || runsPage.calls.add(k);
    return renderMap();
  }
  const cardClicked = e.target.closest("[data-mid]");
  if (cardClicked) {
    const id = cardClicked.dataset.mid;
    if (mapPage.pick?.id === id) {
      mapPage.pick = null;
      return renderMap();
    }
    return openPick(id);
  }
  if (e.target.closest("[data-xclose]") || (graph && !graphMoved && mapPage.pick)) {
    mapPage.pick = null;
    renderMap();
  }
});
