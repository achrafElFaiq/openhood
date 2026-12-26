// Small pieces of the page used everywhere, and its colours.

export const $ = (s) => document.querySelector(s);

export const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

// colour = kind of object (fixed palette)
const KIND_COLOUR = {
  function: "#60a5fa",
  method: "#22d3ee",
  library: "#a1a1aa",
};

export const colorOf = (n) => KIND_COLOUR[n.kind];

export const where = (n) =>
  !n.file ? "" : !n.line ? n.file : `${n.file}:${n.line}${n.end_line && n.end_line !== n.line ? "–" + n.end_line : ""}`;

export const isFunction = (n) => n.kind === "function" || n.kind === "method";

export const still = matchMedia("(prefers-reduced-motion: reduce)");

export const statusColour = (c) =>
  ({ 2: "#22c55e", 3: "#3b82f6", 4: "#f97316", 5: "#ef4444" })[String(c)[0]] || "#a1a1aa"; // the status colours, stronger: the overview is read at a glance

export const colourTag = (t, c) => `<span class="tag" style="--c:${c}">${esc(t)}</span>`;

export const METHOD_COLOUR = {
  GET: "#22c55e",
  POST: "#3b82f6",
  PUT: "#f59e0b",
  PATCH: "#f59e0b",
  DELETE: "#ef4444",
  WEBSOCKET: "#a855f7",
};

export const titleOf = (n) =>
  isFunction(n) ? `${n.kind === "method" ? n.full.split(".").slice(-2).join(".") : n.name}()` : n.name;

export const block = (title, rows) =>
  rows.length ? `<h3>${title} <span class="h3n">${rows.length}</span></h3><div class="tbl">${rows.join("")}</div>` : "";

export const linkRow = (n, meta = "") =>
  `<div class="tr go" data-go="${esc(n.id)}"><span class="who" style="--c:${n.entry ? "#f472b6" : colorOf(n)}"><i></i><code>${esc(titleOf(n))}</code>${n.file ? `<span class="mod">${esc(n.file)}</span>` : ""}</span><span class="meta">${esc(meta)}</span></div>`;

export const oneLine = (v) => (typeof v === "string" ? v : JSON.stringify(v));

// one line per field: name, type; its notes below
export const fieldLine = (name, type, format = "", notes = [], cls = "") =>
  `<div class="fr ${cls}"><b>${name}</b><span>${type}</span><small>${esc(format)}</small>${notes
    .filter(Boolean)
    .map((t) => `<div class="nt">${esc(t)}</div>`)
    .join("")}</div>`;

export const fieldRow = (f) =>
  fieldLine(`${esc(f.name)}${f.required ? "<i>required</i>" : ""}`, esc(f.type), f.in, [
    f.default != null ? `default ${f.default}` : "",
  ]);

// a long list shows its start, and how many more there are
export const capped = (rows, keep = 10) =>
  rows.length <= keep + 2
    ? rows.join("")
    : `${rows.slice(0, keep).join("")}<div class="rest" hidden>${rows.slice(keep).join("")}</div><button type="button" class="more">Show ${(rows.length - keep).toLocaleString()} more</button>`;

export const statusTextColour = (c) =>
  ({ 2: "#34d399", 3: "#60a5fa", 4: "#fb923c", 5: "#f87171" })[String(c)[0]] || "#a1a1aa";

export const ZOOM_BUTTONS = `<div class="xctl"><button class="btn icon" data-xz="out" title="Zoom out"><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></button><button class="btn icon" data-xz="in" title="Zoom in"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button><button class="btn icon" data-xz="fit" title="Fit"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div>`;

addEventListener("pointerover", (e) => {
  const el = e.target;
  if (!(el instanceof HTMLElement) || getComputedStyle(el).textOverflow !== "ellipsis") return;
  if (el.scrollWidth > el.clientWidth) {
    if (!el.title) {
      el.title = el.textContent;
      el.dataset.cut = "";
    }
  } else if ("cut" in el.dataset) {
    el.removeAttribute("title");
    delete el.dataset.cut;
  }
});
