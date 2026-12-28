// The box over the code: the value of a variable, or a call.
import { highlightPy } from "./code.js";
import { renderCompare } from "./compare.js";
import { variablesOf } from "./function_panel.js";
import { esc } from "./html.js";
import { pulse } from "./live_graph.js";
import { select } from "./routes.js";
import { renderRuns } from "./runs.js";
import { inPanelNow } from "./side_panel.js";
import {
  comparePage,
  lookNode,
  lookRun,
  looked,
  onCompare,
  onSavedRun,
  pickedCalls,
  pickedStep,
  runsPage,
  state,
  stepsOf,
} from "./state.js";
import { ms } from "./words.js";

let boxedWord = null,
  openTimer = 0,
  closeTimer = 0; // what the floating box is next to; timers to open and to close it

const isBoxOpen = () => valueBox.classList.contains("on");

function placeBox(word, kind, html) {
  // under the word, its arrow on it; above when there is no room below. Sizes follow the line of code
  const was = isBoxOpen() && boxedWord?.isConnected;
  boxedWord = word;
  valueBox.dataset.kind = kind;
  valueBox.innerHTML = `<div class="tb">${html}</div>`;
  const at = word.getBoundingClientRect(),
    box = word.closest("#side, .xside").getBoundingClientRect(),
    gap = at.height * 0.6;
  valueBox.style.maxWidth = `${box.width - 2 * gap}px`; // inside the panel, and inside the window: on the side with more room when it does not fit
  const down = box.bottom - at.bottom - 2 * gap,
    upward = at.top - box.top - 2 * gap,
    below = valueBox.offsetHeight <= down || down >= upward;
  valueBox.firstChild.style.maxHeight = `${Math.min(below ? down : upward, innerHeight * 0.6)}px`;
  const width = valueBox.offsetWidth,
    height = valueBox.offsetHeight,
    left = Math.max(box.left + gap, Math.min(at.left - gap, box.right - width - gap));
  valueBox.style.setProperty("--ax", `${Math.max(gap, Math.min(at.left + at.width / 2 - left, width - gap))}px`);
  valueBox.classList.toggle("up", !below);
  if (!was) valueBox.style.transition = "none"; // a box that opens appears in place; one already open moves to the new word
  valueBox.style.left = `${left}px`;
  valueBox.style.top = `${below ? at.bottom + gap : at.top - gap - height}px`;
  if (!was) {
    void valueBox.offsetWidth;
    valueBox.style.transition = "";
  }
  valueBox.classList.add("on");
}

function showCall(word, number = 0) {
  // one call: its time, what it received and gave back; several functions: one line each
  const calls = word.dataset.ks
    .split(",")
    .map((i) => lookRun().steps[i])
    .filter(Boolean);
  if (!calls.length) return;
  const valueHtml = (text) => `<pre class="val">${highlightPy(text)}</pre>`,
    one = new Set(calls.map((call) => call.node)).size === 1;
  let html;
  if (!one)
    html =
      `<div class="vh"><b>${esc(calls[0].via?.package || "")}</b><span class="vk">${calls.length} calls</span></div>` +
      calls
        .slice(0, 80)
        .map(
          (call) =>
            `<div class="tr go" data-open="${call.id}"><span class="who"><code>${esc(call.name)}()</code></span><span class="meta">${call.over ? ms(call.ms) : "running"}</span></div>`,
        )
        .join("");
  else {
    const call = calls[Math.min(number, calls.length - 1)];
    html =
      `<div class="vh"><b>${esc(call.name)}()</b><span class="vk">${call.over ? ms(call.ms) : "running"}${call.net ? ` · ${[...call.net].map(esc).join(", ")}` : ""}</span>${
        calls.length > 1
          ? `<span class="vp">${calls
              .slice(0, 60)
              .map((_, i) => `<button data-ck="${i}" class="${i === number ? "on" : ""}">${i + 1}</button>`)
              .join("")}${calls.length > 60 ? ` of ${calls.length.toLocaleString()}` : ""}</span>`
          : ""
      }</div>` +
      `<div class="ba">Received</div>${call.args.length ? call.args.map((arg) => `<div class="ba an">${esc(arg.name)}</div>${valueHtml(arg.value)}`).join("") : `<p class="none">No arguments</p>`}` +
      (call.over
        ? `<div class="ba">${call.error ? "Raised" : "Returned"}</div>${call.error ? `<pre class="val err">${esc(call.error)}</pre>` : call.value === undefined ? `<p class="none">${call.items} items</p>` : valueHtml(call.value)}`
        : "");
  }
  valueBox.dataset.k = number;
  lightVar(null);
  placeBox(word, "call", html);
}

const openCall = (x) => {
  hideBox();
  if (onCompare()) {
    const all = stepsOf(x.node);
    comparePage.picks[looked.half] = { run: looked.rid, steps: all.map((k) => k.id), nth: all.indexOf(x) };
    return renderCompare();
  }
  if (onSavedRun()) {
    const all = stepsOf(x.node);
    runsPage.pick = { run: looked.rid, steps: all.map((k) => k.id), nth: all.indexOf(x) };
    return renderRuns();
  }
  const call = stepsOf(x.node).indexOf(x),
    same = state.panel && state.panel.node === x.node && (pickedCalls[x.node] ?? 0) === call;
  state.openedFrom = state.panel && !same ? inPanelNow() : null;
  pickedCalls[x.node] = call;
  document.body.classList.add("side-open");
  state.linksLit = true;
  select(x.node);
  pulse();
};

document.addEventListener("click", (e) => {
  const pass = e.target.closest?.("#vtip [data-vp]");
  if (pass && boxedWord) return showVar(boxedWord, +pass.dataset.vp);
  const callButton = e.target.closest?.("#vtip [data-ck]");
  if (callButton && boxedWord) return showCall(boxedWord, +callButton.dataset.ck);
  const openButton = e.target.closest?.("#vtip [data-open]");
  if (openButton) return openCall(lookRun().steps[openButton.dataset.open]);
  const word = e.target.closest?.(".runfn .cl2");
  if (!word) return;
  const calls = word.dataset.ks.split(",").map((id) => lookRun().steps[id]);
  if (new Set(calls.map((call) => call.node)).size === 1) openCall(calls[isBoxOpen() ? +valueBox.dataset.k || 0 : 0]);
});

// a variable under the pointer: its values float over the code, next to it
const valueBox = document.body.appendChild(Object.assign(document.createElement("div"), { id: "vtip" }));

function showVar(word, number = null) {
  // its value at that line: after the statement it is in ran, each time it ran
  const card = lookNode(),
    step = card && pickedStep(card),
    name = word.dataset.v;
  if (!step) return;
  const line = card.line + +word.closest(".l").dataset.i,
    valueHtml = (text) => `<pre class="val">${highlightPy(text)}</pre>`;
  const at = Object.entries(step.spans || {})
    .map(([from, to]) => [+from, to])
    .filter(([from, to]) => from <= line && line <= to)
    .sort((x, y) => y[0] - x[0])[0]?.[0];
  const head = line <= (step.head ?? card.line),
    vals = head
      ? [variablesOf(step).get(name)?.before].filter((x) => x != null)
      : (step.seen?.[at] || []).map((pass) => step.texts[pass[name]]).filter((x) => x != null);
  const i = Math.min(number ?? vals.length - 1, vals.length - 1),
    many = vals.length > 1;
  const note = head
    ? "when it was called"
    : !step.over
      ? "running"
      : !vals.length
        ? (step.lines || []).includes(line) || at != null
          ? ""
          : "this line did not run"
        : many
          ? `after line ${at} · ${vals.length < PASSES ? "pass" : `first ${PASSES} passes`}`
          : `after line ${at}`;
  lightVar(name);
  placeBox(
    word,
    "var",
    `<div class="vh"><b>${esc(name)}</b><span class="vk">${note}</span>${many ? `<span class="vp">${vals.map((_, x) => `<button data-vp="${x}" class="${x === i ? "on" : ""}">${x + 1}</button>`).join("")}</span>` : ""}</div>` +
      (vals.length ? valueHtml(vals[i]) : `<p class="none">${note ? "No value" : "Not recorded on this line"}</p>`),
  );
}

const PASSES = 20; // of a loop, kept by the recorder (variables.py)

const lightVar = (name) =>
  document.querySelectorAll(".runfn .vr").forEach((x) => x.classList.toggle("on", x.dataset.v === name)); // the same variable, everywhere in the code

export const hideBox = () => {
  clearTimeout(openTimer);
  valueBox.classList.remove("on");
  boxedWord = null;
  lightVar(null);
};

document.addEventListener("pointerover", (e) => {
  // a short wait before opening, so passing over the code opens nothing; once open, it follows the pointer
  const b = e.target.closest?.(".runfn .vr, .runfn .cl2");
  if (b) {
    clearTimeout(closeTimer);
    clearTimeout(openTimer);
    if (b === boxedWord && isBoxOpen()) return;
    const show = () => (b.matches(".vr") ? showVar(b) : showCall(b));
    return isBoxOpen() ? show() : (openTimer = setTimeout(show, 90));
  }
  clearTimeout(openTimer);
  if (e.target.closest?.("#vtip")) return clearTimeout(closeTimer);
  if (isBoxOpen()) {
    clearTimeout(closeTimer);
    closeTimer = setTimeout(hideBox, 180);
  } // time to move onto it, to scroll a long value
});

document.addEventListener(
  "scroll",
  (e) => {
    if (!valueBox.contains(e.target)) hideBox();
  },
  true,
);
