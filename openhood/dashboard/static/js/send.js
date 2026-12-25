// API page: the form of a route, and the run it starts.
import { jsonHtml } from "./code.js";
import { fillFunction, functionBox } from "./function_panel.js";
import { $, esc, statusTextColour, still } from "./html.js";
import { renderFlow } from "./live_graph.js";
import { api, setBig } from "./routes.js";
import { addEvent, labelCard, labelRoute, newRun } from "./run.js";
import { deref, notesOf, operationOf, requestOf, schemaTree, twoTabs, typeOf } from "./schema.js";
import { post } from "./server.js";
import { closeSide } from "./side_panel.js";
import { cardsById, onSavedRun, pickedCalls, state } from "./state.js";
import { ms } from "./words.js";

const playButton = (r) =>
  `<button type="button" class="play" data-run="${esc(r.id)}"><svg viewBox="0 0 24 24"><path class="a" d="M8 5.5v13l11-6.5z"/><path class="b" d="M7 7h10v10H7z"/></svg></button>`;

export const typedIn = {}; // what was typed, per route

const fieldKey = (field) => `${field.in}:${field.name}`;

const SECRET =
  /password|passwd|pwd|passphrase|secret(?!ar)|credential|apikey|authorization|cookie|(private|access|stripe|signing|encryption)key|signature|jwt|ssn$|cardnumber|^cvv|^cvc|^dsn$|databaseurl|connectionstring|sessionid|(^|[a-z])token$|^otp$|^pin$/; // as _NAMES in show.py

const hiddenField = (field) =>
  [field.schema, ...(field.schema.anyOf || [])].some((option) => option.format === "password") ||
  (!/integer|number|boolean/.test(field.schema.type || "") &&
    SECRET.test(field.name.toLowerCase().replace(/[^a-z0-9]/g, "")));

function choicesOf(schema) {
  // the values to choose from, null when any value can be typed. An optional one is written "this, or null"
  const kinds = (schema.anyOf || schema.oneOf || [schema]).map(deref).filter((option) => option.type !== "null");
  const all = kinds.map(
    (option) =>
      option.enum ||
      (option.const !== undefined ? [option.const] : option.type === "boolean" ? ["true", "false"] : null),
  );
  return all.length && all.every(Boolean) ? all.flat().filter((option) => option !== null) : null;
}

export function runForm(route) {
  const typed = typedIn[route.id] || {};
  const field = (f) => {
    const key = esc(fieldKey(f)),
      value = String(typed[fieldKey(f)] ?? (typeof f.value === "object" ? JSON.stringify(f.value) : (f.value ?? "")));
    const label = `<label>${esc(f.name)}${f.required ? "<i>required</i>" : ""}<small>${f.in === "auth" ? `authorization, ${f.how}` : f.in === "body" ? esc(f.media.split("/").pop()) : f.in}</small></label>`;
    if (f.in === "body")
      return `<div class="rf wide one">${label}<textarea data-f="${key}" spellcheck="false">${esc(value)}</textarea></div>`;
    const opts = choicesOf(f.schema),
      [limits, says] = notesOf(f.raw || {});
    return `<div class="rf">${label}<div><p class="pnote">${[f.raw ? `<code>${esc(typeOf(f.raw))}</code>` : "", esc(limits || ""), esc(f.says || says || "")].filter(Boolean).join(" · ")}</p>${
      f.file
        ? `<input type="file" data-f="${key}"${f.many ? " multiple" : ""}>`
        : opts
          ? `<select data-f="${key}">${f.required ? "" : "<option></option>"}${opts.map((option) => `<option${String(option) === value ? " selected" : ""}>${esc(option)}</option>`).join("")}</select>`
          : `<input data-f="${key}" type="${f.secret || hiddenField(f) ? "password" : "text"}" autocomplete="off" spellcheck="false" value="${esc(value)}" placeholder="${esc(f.schema.type || "")}">`
    }</div></div>`;
  };
  const all = requestOf(route),
    body = all.find((f) => f.in === "body"),
    form = all.filter((f) => f.in === "form"),
    small = all.filter((f) => f !== body && f.in !== "form"),
    operation = operationOf(route),
    list = (l) => `<div class="rfs">${l.map(field).join("")}</div>`;
  const content = Object.values(deref(operation?.requestBody).content || {})[0],
    head = (f, need) =>
      `<div class="sh">Request body${need ? "<i>required</i>" : ""}${/[/+]json$/.test(f.media) ? "" : `<small>${esc(f.media)}</small>`}</div>`;
  return (
    `<form class="ask${body ? " in" : ""}" novalidate><div>${small.length ? `<div class="sh">Parameters</div>${list(small)}` : `<div class="${body || form.length ? "bo" : ""}"><div class="sh">Parameters</div><p class="nop">No parameters</p></div>`}${form.length ? head(form[0], deref(operation?.requestBody).required) + list(form) : ""}` +
    `${body ? head(body, body.required) + (content?.schema ? twoTabs(field(body), schemaTree(content.schema)) : `<div class="ex">${field(body)}</div>`) : ""}</div>${playButton(route)}</form><div id="s-runmsg"></div>`
  );
}

const isJson = (text) => {
  try {
    JSON.parse(text);
    return true;
  } catch {
    return false;
  }
};

async function buildRequest(route) {
  const inputOf = (field) => $(`#tree [data-f="${CSS.escape(fieldKey(field))}"]`),
    query = new URLSearchParams(),
    headers = [],
    cookies = [],
    form = new FormData();
  let path = route.full_path,
    body = null,
    media = null;
  for (const field of requestOf(route)) {
    const input = inputOf(field),
      value = input.value;
    if (field.required && !value) throw new Error(`${field.name} is required`);
    if (field.in === "path") path = path.replace(new RegExp(`{${field.name}(:\\w+)?}`), () => value);
    else if (field.in === "body") {
      if (/json/.test(field.media) && value.trim())
        try {
          JSON.parse(value);
        } catch (e) {
          throw new Error(`The body is not valid JSON: ${e.message}`);
        }
      body = value;
      media = field.any && isJson(value) ? "application/json" : field.media;
    } else if (field.in === "form") {
      media = field.media;
      for (const x of field.file ? input.files : value === "" && !field.required ? [] : [value])
        form.append(field.name, x);
    } else if (value === "" && !field.required) continue;
    else if (field.in === "query")
      (field.schema.type === "array" || (field.schema.anyOf || []).some((x) => x.type === "array")
        ? value.split(",").map((x) => x.trim())
        : [value]
      ).forEach((x) => query.append(field.name, x));
    else if (field.in === "header") headers.push([field.name, value]);
    else if (field.in === "cookie") cookies.push(`${field.name}=${value}`);
    else if (field.in === "auth")
      headers.push(["authorization", field.how === "basic" ? `Basic ${btoa(value)}` : `Bearer ${value}`]);
  }
  if (cookies.length) headers.push(["cookie", cookies.join("; ")]);
  if (media && body === null) {
    const x = new Response(/multipart/.test(media) ? form : new URLSearchParams(form));
    media = x.headers.get("content-type");
    body = new Uint8Array(await x.arrayBuffer());
  }
  if (body === "") body = null;
  if (body !== null) headers.push(["content-type", media]);
  const bytes = typeof body === "string" ? new TextEncoder().encode(body) : body || new Uint8Array();
  let bin = "";
  for (let i = 0; i < bytes.length; i += 32768) bin += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return {
    route: route.id,
    method: route.method === "ANY" ? "GET" : route.method,
    path,
    query: query.toString(),
    headers,
    body: btoa(bin),
  };
}

export const playButtons = () =>
  document.querySelectorAll("#tree [data-run]").forEach((b) => {
    const busy = state.run?.route === b.dataset.run && !state.run.done;
    b.classList.toggle("busy", busy);
    b.title = busy ? "Stop" : "Run";
  });

// the play button of the open route: run it, or stop it
export const playOrStop = (id) =>
  state.run?.route === id && !state.run.done ? stopRun() : startRun(api.routes.find((x) => x.id === id));

const stopRun = () => post("/api/cancel", { id: state.run.id });

async function startRun(route) {
  let req;
  try {
    req = await buildRequest(route);
  } catch (event) {
    $("#s-runmsg").textContent = event.message;
    return;
  }
  $("#s-runmsg").textContent = "";
  const mine = (state.run = newRun(route.id));
  const finish = () => {
    mine.done = true;
    for (const [id, card] of mine.nodes) if (card.state === "now" && id !== mine.route) labelCard(mine, id);
  }; // those that were still running did not finish
  for (const k in pickedCalls) delete pickedCalls[k];
  state.linksLit = false;
  state.card = "api";
  closeSide();
  setBig(false);
  $("#tree .rr.sel")?.scrollIntoView({ block: "nearest" });
  showRun();
  try {
    mine.id = (await post("/api/run", req)).id;
    await Promise.allSettled(
      $("#explorer")
        .getAnimations()
        .map((a) => a.finished),
    ); // the side bar is in place before the first card
    for (let since = 0; !mine.done && state.run === mine; ) {
      const answer = await fetch(`/api/run?id=${mine.id}&since=${since}`).then((y) => y.json());
      if (state.run !== mine) return;
      since += answer.events.length;
      let due = performance.now();
      const pace = Math.min(160, 4000 / Math.max(1, answer.events.filter((event) => event.t === "start").length)); // a run is faster than the eye: its cards appear one after the other
      for (const event of answer.events) {
        const had = mine.nodes.size;
        addEvent(mine, event);
        if (mine.nodes.size > had && !document.hidden && !still.matches) {
          due += pace;
          const early = due - performance.now();
          if (early <= 0) continue; // drawing takes longer than the pace: the next cards are drawn together
          showRun();
          await new Promise((ok) => setTimeout(ok, early));
          if (state.run !== mine) return;
        }
      }
      if (answer.done) finish();
      if (answer.events.length || answer.done) showRun();
      if (!answer.done) await new Promise((ok) => setTimeout(ok, 120));
    }
  } catch (event) {
    finish();
    mine.response = {
      lost: true,
      error: { text: `Connection with the app lost: ${event.message}`, trace: "" },
      headers: [],
      body: "",
    };
    showRun();
  }
}

function showRun() {
  playButtons();
  const route = state.run.route;
  if (state.run.response)
    labelRoute(
      state.run,
      state.run.response.status,
      state.run.response.ms,
      state.run.response.lost || state.run.response.error?.text === "Stopped",
    );
  else state.run.nodes.set(route, { state: "now", text: "running" });
  if (state.card && !document.body.classList.contains("ov")) {
    renderFlow(false);
  }
  if (state.route === route && $("#runout")) $("#runout").innerHTML = runResult(api.routes.find((x) => x.id === route));
  if (!onSavedRun() && state.panel?.node && functionBox()) fillFunction(cardsById[state.panel.node]);
}

export function runResult(r) {
  if (state.run?.route !== r.id) return "";
  const response = state.run.response;
  if (!response) return "";
  return (
    `<div class="sh">Response${response.status ? `<em class="code" style="--c:${statusTextColour(response.status)}">${response.status}</em>` : ""}<small>${ms(response.ms)}</small></div>` +
    (response.body
      ? `<div class="ex"><pre class="val">${jsonHtml(response.body)}</pre></div>${response.kept ? `<p class="nop">The first ${response.kept.toLocaleString()} of ${response.size.toLocaleString()} bytes</p>` : ""}`
      : response.error
        ? ""
        : `<p class="nop">No body</p>`) +
    (response.error ? `<div class="ex"><pre class="val err">${esc(response.error.text)}</pre></div>` : "")
  );
}
