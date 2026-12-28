// API page: the routes and their documentation.
import { $, METHOD_COLOUR, capped, esc, fieldRow, still } from "./html.js";
import { renderFlow } from "./live_graph.js";
import { operationOf, refName, responsesOf, schemaFields, typeOf } from "./schema.js";
import { playButtons, playOrStop, runForm, runResult, typedIn } from "./send.js";
import { APP, LIVE } from "./server.js";
import { closeSide, inPanel, openSide } from "./side_panel.js";
import { cardsById, state } from "./state.js";

export const renderTree = () => renderRoutes();

$("#tree").addEventListener("click", (e) => {
  const runButton = e.target.closest("[data-run]");
  if (runButton) return playOrStop(runButton.dataset.run);
  const exampleTab = e.target.closest("[data-ex]");
  if (exampleTab) return void exampleTab.closest(".ex").classList.toggle("alt", !!exampleTab.dataset.ex);
  const more = e.target.closest(".more");
  if (more) {
    const el = more.previousElementSibling,
      n = el.children.length;
    el.hidden = !el.hidden;
    more.textContent = el.hidden ? `Show ${n.toLocaleString()} more` : "Show less";
    return;
  }
  if (inPanel(e)) return;
  const line = e.target.closest("[data-route]");
  if (line) state.route === line.dataset.route ? foldRow() : openRow(line.dataset.route);
});

$("#tree").addEventListener("input", (e) => {
  if (e.target.dataset.f && e.target.type !== "file")
    (typedIn[state.route] ||= {})[e.target.dataset.f] = e.target.value;
});

$("#tree").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.dataset.f && (e.metaKey || e.ctrlKey || e.target.tagName === "INPUT")) {
    e.preventDefault();
    playOrStop(state.route);
  }
});

$("#tree").addEventListener(
  "toggle",
  (e) => {
    const k = e.target.open && e.target.querySelector(":scope > .kids[data-refs]:empty");
    if (!k) return;
    const refs = JSON.parse(k.dataset.refs);
    k.innerHTML = refs
      .map((f) => (refs.length > 1 ? `<div class="st">${esc(refName(f))}</div>` : "") + schemaFields({ $ref: f }))
      .join("");
  },
  true,
);

$("#tree").addEventListener("submit", (e) => e.preventDefault());

const slide = (el, back) =>
  el.animate(
    [
      { height: 0, opacity: 0, paddingTop: 0, paddingBottom: 0 },
      { height: `${el.offsetHeight}px`, opacity: 1 },
    ],
    {
      duration: 220,
      easing: "cubic-bezier(.3, 0, .2, 1)",
      direction: back ? "reverse" : "normal",
      fill: back ? "forwards" : "none",
    },
  ).finished;

function openRow(id) {
  state.route = id;
  renderTree();
  const el = $("#tree .rbody");
  if (el && !still.matches) slide(el);
}

async function foldRow() {
  const el = $("#tree .rbody"),
    id = state.route;
  if (el && !still.matches && !document.hidden) await slide(el, true);
  if (state.route === id) {
    state.route = null;
    renderTree();
  }
}

export function setBig(on) {
  // the routes: one big card, or the side bar next to the graph; the card moves from one place to the other
  const el = $("#explorer"),
    was = document.body.classList.contains("apidoc");
  if (was === on) return;
  const box = () => {
      const rect = el.getBoundingClientRect();
      return {
        position: "fixed",
        margin: 0,
        left: `${rect.left}px`,
        top: `${rect.top}px`,
        width: `${rect.width}px`,
        height: `${rect.height}px`,
      };
    },
    from = box();
  document.body.classList.toggle("apidoc", on);
  const to = box();
  if (!still.matches && !document.hidden && parseFloat(from.width) && parseFloat(to.width))
    el.animate([from, to], { duration: 420, easing: "cubic-bezier(.5, 0, .2, 1)" });
}

$("#search").addEventListener("input", renderTree);

$("#to-doc").onclick = () => {
  // from a run back to the page of its route; what was typed stays
  closeSide();
  if (!state.route && state.run) {
    state.route = state.run.route;
    renderTree();
  }
  setBig(true);
  $("#tree .ropen")?.scrollIntoView({ block: "start" });
};

export const api = {
  tags: APP.tags,
  routes: APP.routes.map((route, i) => {
    const body = route.parameters.filter((parameter) => parameter.in === "body");
    return {
      id: `route:${i}`,
      method: route.method,
      full_path: route.path,
      file: route.file,
      line: route.line,
      fn: route.function,
      docs: {
        summary: route.summary || "",
        description: route.description || "",
        tags: route.tags,
        deprecated: route.deprecated,
        in_schema: route.in_schema,
        extra: route.openapi_extra,
        parameters: route.parameters.filter((parameter) => parameter.in !== "body"),
        any_body: !route.parameters_known,
        body: body.length
          ? {
              required: body.some((parameter) => parameter.required),
              media_type: (body.find((parameter) => /multipart/.test(parameter.media_type)) || body[0]).media_type,
            }
          : null,
      },
    };
  }),
};

for (const r of api.routes)
  cardsById[r.id] = {
    id: r.id,
    kind: "run",
    entry: true,
    name: `${r.method} ${r.full_path}`,
    file: r.file,
    line: r.line,
  };

export async function showApi() {
  const here = !document.body.classList.contains("ov");
  document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  state.card = "api";
  state.linksLit = false;
  closeSide();
  setBig(here || !state.run);
  renderTree();
  renderFlow(); // pressed again: back to the big card
}

export async function openRoute(id) {
  document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  state.card = "api";
  state.linksLit = false;
  state.route = id;
  closeSide();
  setBig(state.run?.route !== id);
  renderTree();
  renderFlow();
}

export function groupsOf(list) {
  // grouped by first tag, in the order the app declares them; no headings when nothing is tagged
  const declared = api.tags;
  const groups = new Map(declared.map((tag) => [tag.name, []])),
    says = new Map(declared.map((tag) => [tag.name, tag.description]));
  for (const route of list) {
    const tag = route.docs.tags[0] || "";
    (groups.get(tag) || groups.set(tag, []).get(tag)).push(route);
  }
  return { says, shownGroups: [...groups].filter(([, routes]) => routes.length).sort(([a], [b]) => !a - !b) };
}

export function grouped(list, row) {
  const { says, shownGroups } = groupsOf(list),
    tagged = api.routes.some((route) => route.docs.tags.length);
  return (
    shownGroups
      .map(
        ([tag, routes]) =>
          (tagged
            ? `<div class="rg">${esc(tag || "No tag")}${says.get(tag) ? `<em>${esc(says.get(tag))}</em>` : ""}<span>${routes.length}</span></div>`
            : "") + routes.map(row).join(""),
      )
      .join("") || `<div class="xnote">Nothing matches.</div>`
  );
}

// the title someone wrote; without one, FastAPI makes it from the function's name, which says nothing more
const titleOfRoute = (route) => {
  const title = route.docs.summary || "";
  return route.fn && title.toLowerCase() === route.fn.replace(/_/g, " ").toLowerCase() ? "" : title;
};

function renderRoutes() {
  const typed = $("#search").value.trim().toLowerCase();
  const list = api.routes.filter(
    (route) =>
      !typed ||
      `${route.method} ${route.full_path} ${route.file} ${route.docs.tags.join(" ")} ${route.docs.summary}`
        .toLowerCase()
        .includes(typed),
  );
  const bar = (route) => {
    const open = route.id === state.route;
    return (
      `<section class="rcard${open ? " ropen" : ""}${route.docs.deprecated ? " dep" : ""}" style="--c:${METHOD_COLOUR[route.method] || "#a1a1aa"}"><div class="rr${open ? " sel" : ""}" data-route="${esc(route.id)}"><span class="mth">${esc(route.method)}</span>` +
      `<span class="rp"><b>${esc(route.full_path || "?")}</b><span class="sum">${esc(titleOfRoute(route) || route.docs.description.trim().split("\n")[0])}</span><span class="src">${route.fn ? esc(route.fn) + "() · " : ""}${esc(route.file.split("/").pop())}</span></span><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></div>${open ? `<div class="rbody">${sideRoute(cardsById[route.id])}</div>` : ""}</section>`
    );
  };
  const models = Object.entries(LIVE.openapi?.components?.schemas || {}).filter(
    ([name]) => !typed || name.toLowerCase().includes(typed),
  );
  $("#tree").innerHTML =
    (APP.problem ? `<p class="nop">OpenAPI document not available: ${esc(APP.problem)}</p>` : "") +
    grouped(list, bar) +
    (models.length
      ? `<div class="schemas bo"><div class="rg">Schemas<span>${models.length}</span></div>${models.map(([name, schema]) => `<details class="sf"><summary class="sr"><b>${esc(name)}</b><span>${esc(typeOf(schema))}</span><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></summary><div class="kids" data-refs="${esc(JSON.stringify([`#/components/schemas/${name.replace(/~/g, "~0").replace(/\//g, "~1")}`]))}"></div></details>`).join("")}</div>`
      : "");
  playButtons();
}

export function select(id) {
  if (!cardsById[id]) return;
  state.card = id;
  document.body.classList.remove("inv", "api", "rv", "mv", "cv");
  if (cardsById[id].entry) {
    if (state.route !== id) {
      state.route = id;
      renderTree();
    }
  } else openSide(id);
  renderFlow();
}

function sideRoute(card) {
  const route = api.routes.find((x) => x.id === card.id);
  const docs = route.docs;
  const operation = operationOf(route),
    text = operation?.description ?? docs.description;
  const marks = [
    docs.deprecated ? "deprecated" : "",
    route.method !== "WEBSOCKET" && !docs.in_schema ? "hidden in Swagger" : "",
  ].filter(Boolean);
  const title = titleOfRoute(route);
  const about =
    (title ? `<b>${esc(title)}</b>` : "") +
    (text
      ? `<p>${esc(text.trim())
          .replace(/`([^`\n]+)`/g, "<code>$1</code>")
          .replace(/([^\n])\n(?![\n\s*-])/g, "$1 ")}</p>`
      : "") +
    (marks.length ? `<div class="chips">${marks.map((t) => `<span>${esc(t)}</span>`).join("")}</div>` : "");
  const runs = route.method !== "WEBSOCKET";
  const part = (name, html) => `<div class="part"><div class="sh">${name}</div>${html}</div>`;
  return (
    (runs
      ? `<div class="rrun">${runForm(route)}<div id="runout">${runResult(route)}</div></div>`
      : part("Parameters", capped(docs.parameters.map(fieldRow)) || `<p class="nop">No parameters</p>`)) +
    `<div class="rdoc">` +
    (about ? `<div class="rd">${about}</div>` : "") +
    (operation ? part("Responses", responsesOf(operation)) : "") +
    (docs.extra
      ? part(
          "OpenAPI extra",
          `<div class="ex"><pre class="val">${esc(typeof docs.extra === "string" ? docs.extra : JSON.stringify(docs.extra, null, 2))}</pre></div>`,
        )
      : "") +
    "</div>"
  );
}
