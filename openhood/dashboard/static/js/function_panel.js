// What a function did in a run: its times, its code, what it called and gave back.
import { codeBox, highlightPy } from "./code.js";
import { esc, fieldLine } from "./html.js";
import { ask } from "./server.js";
import { lookNode, lookRun, looked, onCompare, onSavedRun, pickedCallOf, pickedStep, stepsOf } from "./state.js";
import { hideBox } from "./value_box.js";
import { ms, runAt } from "./words.js";

async function codeSection(card) {
  // the code of a function that ran, from its file
  if (!card.file || !card.first) return ""; // no line: it is no longer in the code
  const found = await ask(
    `/api/code?file=${encodeURIComponent(card.file)}&name=${encodeURIComponent(card.full)}&line=${card.first}`,
  );
  if (!found) return "";
  card.line = card.first + found.skipped;
  card.end_line = card.line + found.code.split("\n").length - 1;
  return codeBox(card.file, card.line, found.code);
}

export const functionBox = () =>
  document.querySelector(
    onCompare() ? `#cmpv .chalf[data-half="${looked.half}"] .runfn` : onSavedRun() ? "#runs .runfn" : "#side .runfn",
  );

function functionHtml(card) {
  // what a function did in the run: one call of it, picked when it ran several times
  const all = stepsOf(card.id);
  if (!all.length) return "";
  const picked = Math.min(pickedCallOf(card), all.length - 1),
    step = all[picked],
    run = lookRun(),
    val = (name, value) =>
      `<div class="vl">${esc(name)}</div><pre class="val">${highlightPy(value).replace(/<\/span>\n?<span class="l">/g, '</span>\n<span class="l">')}</pre>`;
  const calls = run.steps.filter((other) => other && other.parent === step.id).length,
    addresses = [...(step.net || [])];
  const facts = [
    ["Time", step.over ? ms(step.ms) : run.done ? "Not finished" : "Running"],
    ["Ran", `${all.length} time${all.length > 1 ? "s" : ""}`],
    ["Function calls", String(calls)],
    ["External calls", addresses.length ? addresses.map(esc).join("<br>") : "0"],
    ...(step.error ? [["Error", `<span class="bad">${esc(String(step.error).split("\n")[0])}</span>`]] : []),
    ...(step.caught?.length
      ? [
          [
            "Handled errors",
            step.caught
              .map((c) => `<span class="bad">${esc(c.error.split("\n")[0])}</span> · line ${c.line}`)
              .join("<br>"),
          ],
        ]
      : []),
  ];
  return `<div class="io"><section class="iocard run"><h4><i></i>Execution</h4>${
    all.length > 1
      ? `<div class="calln">${all
          .slice(0, 60)
          .map(
            (_, number) =>
              `<button data-call="${number}" class="${number === picked ? "on" : ""}">${number + 1}</button>`,
          )
          .join("")}${all.length > 60 ? `<small>of ${all.length.toLocaleString()}</small>` : ""}</div>`
      : ""
  }${facts.map(([a, b]) => fieldLine(a, b)).join("")}</section>
    ${codeHtml[card.id] ? `<section class="iocard code"><h4><i></i>Code</h4>${codeHtml[card.id]}</section>` : ""}
    ${codeHtml[card.id] === null && step.args.length ? `<section class="iocard"><h4><i></i>Received</h4>${step.args.map((a) => val(a.name, a.value)).join("")}</section>` : ""}
    ${externalCallsHtml(step)}
    ${step.over ? `<section class="iocard ${step.error ? "err" : "out"}"><h4><i></i>${step.error ? "Raised" : step.value === undefined ? "Yielded" : "Returned"}</h4>${step.error ? `<pre class="val err">${esc(step.error)}</pre>` : step.value === undefined ? `<p class="none">${step.items} item${step.items === 1 ? "" : "s"}</p>` : `<pre class="val">${esc(step.value)}</pre>`}</section>` : ""}</div>`;
}

function externalCallsHtml(step) {
  // each external call: where to, from which line; what was sent and what came back, when Python code sent it
  const lines = new Map();
  for (const [line, addresses] of Object.entries(step.netAt || {})) lines.set(+line, [...addresses]);
  for (const exchange of step.wire || []) if (!lines.has(exchange.line)) lines.set(exchange.line, []);
  if (!lines.size) return "";
  const size = (b) => (b >= 1024 ? `${(b / 1024).toFixed(b >= 10240 ? 0 : 1)} KB` : `${b} bytes`);
  const items = [...lines]
    .sort((a, b) => a[0] - b[0])
    .map(([line, addresses]) => {
      const exchanges = (step.wire || []).filter((exchange) => exchange.line === line),
        name = `<b>${esc(addresses.join(", ") || "connection")}</b><span>line ${line}</span>`;
      if (!exchanges.length)
        return `<div class="sr xc0">${name}<em>content not seen: sent by code written in C</em></div>`;
      return exchanges
        .map(
          (exchange) =>
            `<details class="sf xc"><summary class="sr">${name}<em>${size(exchange.sent)} sent · ${size(exchange.got)} back</em><svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></summary>` +
            `<div class="ba">Sent</div><pre class="val">${esc(exchange.out || "")}</pre><div class="ba">Received</div><pre class="val">${exchange.back ? esc(exchange.back) : "Nothing came back"}</pre></details>`,
        )
        .join("");
    });
  return `<section class="iocard ext"><h4><i></i>External calls<span class="sp">${lines.size}</span></h4>${items.join("")}</section>`;
}

// the code of the function, its variables coloured: a click on one shows its value before the function ran, and after
const codeHtml = {}; // function -> its code

export async function showFunction(card) {
  // fill the panel; the code comes once it is read
  fillFunction(card);
  if (codeHtml[card.id] != null) return;
  codeHtml[card.id] ??= codeHtml[card.id] === null ? null : ""; // "": being read; null: it is no longer in the code, asked again next time
  codeHtml[card.id] = (await codeSection(card)).replace(/^<h3>[\s\S]*?<\/h3>/, "") || null;
  if (lookNode() === card) fillFunction(card);
}

export const variablesOf = (step) =>
  new Map(
    (step.over ? step.vars || [] : step.args.map((arg) => ({ name: arg.name, before: arg.value }))).map((variable) => [
      variable.name,
      variable,
    ]),
  );

export function fillFunction(card) {
  const el = functionBox();
  if (!el) return;
  el.innerHTML = functionHtml(card);
  const under = el.closest("[data-xside]")?.querySelector("header small");
  if (under) under.textContent = runAt(lookRun(), card); // its last line is known with its code
  markLines(card);
  hideBox();
  markCalls(card);
  const step = pickedStep(card);
  if (!step) return; // it has not run yet in this run
  const vars = variablesOf(step),
    own = step.own && new Set(step.own);
  if (!vars.size) return;
  el.querySelector("pre.code")
    ?.querySelectorAll(".l")
    .forEach((line, number) => {
      line.dataset.i = number;
      if (own && !own.has(card.line + number) && card.line + number > step.head) return; // a function written inside this one: its variables are its own
      const walk = document.createTreeWalker(line, NodeFilter.SHOW_TEXT),
        texts = [];
      while (walk.nextNode()) {
        const parent = walk.currentNode.parentElement;
        if (parent === line || parent.matches(".tk-k, .tk-b")) texts.push(walk.currentNode);
      }
      for (const text of texts) {
        const parts = text.data.split(/(?<![.\w])([A-Za-z_]\w*)(?!\w|=(?!=))/);
        if (!parts.some((word, index) => index % 2 && vars.has(word))) continue;
        const pieces = document.createDocumentFragment();
        parts.forEach((word, index) => {
          if (index % 2 && vars.has(word)) {
            const span = document.createElement("span");
            span.className = "vr";
            span.dataset.v = word;
            span.textContent = word;
            pieces.append(span);
          } else if (word) pieces.append(word);
        });
        text.replaceWith(pieces);
      }
    });
}

// the functions it called, on the line that called them: own colour, their run under the pointer, a click opens them
function markCalls(card) {
  const step = pickedStep(card),
    code = functionBox()?.querySelector("pre.code");
  if (!step || !code) return;
  const at = new Map();
  for (const call of lookRun().steps)
    if (call && call.parent === step.id && call.from_line != null)
      (at.get(call.from_line) || at.set(call.from_line, []).get(call.from_line)).push(call);
  for (const [lineNumber, kids] of at) {
    const line =
      code.querySelector(`.l[data-i="${lineNumber - card.line}"]`) ||
      code.querySelectorAll(".l")[lineNumber - card.line];
    if (!line) continue;
    const left = [],
      byName = new Map();
    for (const call of kids)
      (call.via ? left : byName.get(call.name) || byName.set(call.name, []).get(call.name)).push(call);
    for (const [name, calls] of byName) {
      const walk = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
      let hit = null;
      while (!hit && walk.nextNode()) {
        const text = walk.currentNode,
          match = text.parentElement === line && new RegExp(`(?<![\\w])${name}(?=\\s*\\()`).exec(text.data);
        if (match) hit = [text, match.index];
      }
      if (!hit) {
        left.push(...calls);
        continue;
      }
      const [text, start] = hit,
        rest = text.splitText(start);
      rest.splitText(name.length);
      const span = document.createElement("span");
      span.className = "cl2";
      span.dataset.ks = calls.map((call) => call.id).join();
      span.textContent = name;
      rest.replaceWith(span);
    }
    if (left.length)
      line.insertAdjacentHTML(
        "beforeend",
        `<span class="cl2 lc" data-ks="${left.map((call) => call.id).join()}">${esc(left[0].via?.package || left[0].name)} · ${left.length} call${left.length > 1 ? "s" : ""}</span>`,
      );
  }
}

function markLines(card) {
  // the lines that ran, in the code of the panel
  const step = pickedStep(card),
    hit = new Set(step?.lines || []),
    net = step?.netAt || {};
  (onSavedRun()
    ? functionBox()?.querySelectorAll("pre.code .l") || []
    : document.querySelectorAll("#s-body pre.code .l")
  ).forEach((el, index) => {
    const addresses = net[card.line + index];
    el.classList.toggle("hit", hit.has(card.line + index));
    el.classList.toggle("net", !!addresses);
    if (addresses) el.dataset.net = [...addresses].join(" · ");
  });
}
