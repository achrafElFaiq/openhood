// A run: its functions, their calls, what each card says.
import { api } from "./routes.js";
import { cardsById } from "./state.js";
import { ms, place } from "./words.js";

export const newRun = (route, at = Date.now()) => ({
  route,
  at,
  steps: [],
  nodes: new Map(),
  links: new Map(),
  pos: new Map(),
  first: new Map(),
  ext: new Set(),
  free: [],
  response: null,
  done: false,
  no: 0,
  top: 0,
  past: 0,
});

function cardOf(e) {
  // a recorded function -> its card: the same function is the same card, whoever called it
  const id = `run:${e.file}:${e.qualname}:${e.line}`,
    inside = e.qualname.split(".").at(-2);
  cardsById[id] ||= {
    id,
    kind: inside && inside !== "<locals>" ? "method" : "function",
    name: e.name,
    full: e.qualname,
    file: e.file,
    line: e.line,
    first: e.line,
  };
  return id;
}

// The number of a step: one more than everything that had to finish before it. Steps that overlap get the same number.
// top: the highest number inside a step; past: the highest number among the calls a step has finished
const callerOf = (run, s) => (s.parent == null ? run : run.steps[s.parent]);

function tellCallers(run, step) {
  // tell the callers how far this step went
  for (let caller; step !== run; step = caller) {
    caller = callerOf(run, step);
    caller.top = Math.max(caller.top, step.top);
    if (step.over || step.gave) caller.past = Math.max(caller.past, step.top);
  }
}

function numbers(all) {
  // of a node that ran several times: 8, or 3·9, or 3·9+
  const sorted = [...new Set(all.map((step) => step.no))].sort((a, b) => a - b);
  return sorted.slice(0, 2).join("·") + (sorted.length > 2 ? "+" : "");
}

export function addEvent(run, event) {
  if (event.t === "response") return void (run.response = event);
  if (event.t === "net") {
    const step = run.steps[event.id];
    if (!step) return;
    const address = event.port ? `${event.host}:${event.port}` : event.host;
    (step.net ||= new Set()).add(address);
    run.ext.add(step.node);
    ((step.netAt ||= {})[event.line] ||= new Set()).add(address);
    if (step.node) ((addressesOf[step.node] ||= {})[event.line] ||= new Set()).add(address);
    return;
  }
  if (event.t === "wire") return void (run.steps[event.id] && (run.steps[event.id].wire ||= []).push(event));
  if (event.t === "start") addStep(run, event);
  if (event.t === "end")
    Object.assign(run.steps[event.id], {
      ms: event.ms,
      value: event.value,
      error: event.error === "Stopped" ? undefined : event.error,
      lines: event.lines,
      items: event.items,
      vars: event.vars,
      seen: event.seen,
      texts: event.texts,
      spans: event.spans,
      own: event.own,
      head: event.head,
      caught: event.caught,
      over: event.error !== "Stopped",
    });
  if (event.t === "yield") run.steps[event.id].gave = true;
  if (event.t === "end" || event.t === "yield") tellCallers(run, run.steps[event.id]);
  const id = run.steps[event.id]?.node;
  if (id) labelCard(run, id);
}

function addStep(run, event) {
  // a function starts: its card, and the link from the one that called it
  const step = (run.steps[event.id] = {
    ...event,
    node: cardOf(event),
    depth: event.parent == null ? 0 : run.steps[event.parent].depth + 1,
  });
  const caller = callerOf(run, step);
  step.no = step.top = Math.max(caller.no, caller.past) + 1;
  step.past = 0;
  tellCallers(run, step);
  let from = event.parent == null ? run.route : caller.node;
  const link = (a, b) => {
    const k = `${a}>${b}`;
    if (!run.links.has(k)) run.links.set(k, { a, b });
    if (a !== b && !run.first.has(b)) run.first.set(b, a);
  };
  if (event.via && event.parent != null) {
    // the call went through a library
    const box = `lib:${from}:${event.via.package}`;
    cardsById[box] ||= { id: box, kind: "library", name: event.via.package, package: event.via.package };
    link(from, box);
    run.nodes.has(box) || run.nodes.set(box, { state: "ran" });
    from = box;
  }
  link(from, step.node);
  run.nodes.has(step.node) || run.nodes.set(step.node, {});
  return step;
}

export function labelCard(run, id) {
  // what the card of a function says
  const mine = run.steps.filter((step) => step?.node === id),
    busy = mine.some((step) => !step.over);
  run.nodes.set(id, {
    no: numbers(mine),
    state: busy ? "now" : mine.some((step) => step.error) ? "bad" : "ran",
    text: busy
      ? run.done
        ? "not finished"
        : "running"
      : (mine.length > 1 ? `${mine.length} × · ` : "") + ms(Math.max(...mine.map((step) => step.ms))),
  });
}

export const labelRoute = (run, status, took, cut = false) =>
  run.nodes.set(run.route, {
    state: cut ? "now" : !status || status >= 400 ? "bad" : "ran",
    text: cut ? "not finished" : `${status ?? "error"} · ${ms(took)}`,
  });

// a saved run, replayed in the order it happened: the same cards, in the same places, as when it was drawn live
const savedRuns = new Map();

export function savedRun(saved) {
  if (savedRuns.has(saved.run.id)) return savedRuns.get(saved.run.id);
  const name = `${saved.run.method} ${saved.run.route}`,
    route = api.routes.find((known) => `${known.method} ${known.full_path}` === name)?.id || `gone:${name}`,
    run = newRun(route, saved.run.started_at / 1000);
  cardsById[route] ||= { id: route, kind: "run", entry: true, name, file: "", line: 0 };
  labelRoute(run, saved.run.status, saved.run.duration_us / 1000, saved.run.stopped && !saved.run.status);
  for (const call of saved.calls) {
    const step = addStep(run, {
      id: call.step,
      parent: run.steps[call.parent_step] ? call.parent_step : null,
      qualname: call.qualname,
      file: call.file,
      line: call.line,
      name: call.qualname.split(".").pop(),
      via: call.via_package && { package: call.via_package },
    });
    const x = call.detail || {};
    Object.assign(step, {
      over: call.duration_us != null && !(saved.run.stopped && call.output == null && !call.error_no && !call.items),
      ms: (call.duration_us || 0) / 1000,
      error: call.error_no && (saved.errors.find((e) => e.no === call.error_no)?.message || "Error"),
      args: call.input,
      value: call.output ?? undefined,
      items: call.items,
      from_line: x.from_line,
      lines: x.lines || [],
      seen: x.seen,
      texts: x.texts,
      spans: x.spans,
      own: x.own,
      head: x.head,
      vars: x.vars,
      caught: x.caught,
      wire: x.wire,
    });
  }
  for (const call of saved.calls) run.steps[call.step].no = call.order_no; // the number it got then
  for (const x of saved.external) {
    const step = run.steps[x.step];
    if (!step) continue;
    run.ext.add(step.node);
    (step.net ||= new Set()).add(place(x));
    ((step.netAt ||= {})[step.line + x.line_offset] ||= new Set()).add(place(x));
  }
  run.done = true;
  for (const id of new Set(run.steps.filter(Boolean).map((step) => step.node))) labelCard(run, id);
  savedRuns.set(saved.run.id, run);
  return run;
}

const addressesOf = {}; // function -> line -> the addresses it sent something to, from every run since the page was opened
