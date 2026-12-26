// Runs page: what is inside a run.
import { jsonHtml } from "./code.js";
import { esc, fieldLine } from "./html.js";
import { execGraph } from "./saved_graph.js";
import { runsPage } from "./state.js";
import { errText, ms, place, shortErr, shortFn } from "./words.js";

const fieldPlace = (f) => f.place.replace(/<[^>]*>/g, "");

const pairLine = ([name, text]) =>
  `<div class="nrow two2"><b>${esc(name)}</b><div>${text ? `<em>${esc(text)}</em>` : ""}</div></div>`;

export const runDetail = (saved) => {
  const parts = runParts(saved);
  return menuBox(saved.run.id, parts.menu, parts.show);
};

function menuBox(id, menu, show) {
  // a menu, and under it the one thing that is picked
  const on =
    show[runsPage.tab[id]] && menu.find(([key]) => key === runsPage.tab[id])[2] !== 0 ? runsPage.tab[id] : "input";
  return `<div class="rd2"><div class="rmenu">${menu.map(([key, title, count]) => `<button class="ichip${key === on ? " on" : ""}" data-tab="${id}:${key}" aria-pressed="${key === on}"${count === 0 ? " disabled" : ""}>${title}${count == null ? "" : ` <b>${count}</b>`}</button>`).join("")}</div><section class="iocard">${show[on]()}</section></div>`;
}

const FACT_VERB = {
  input: ["receives", "#60a5fa"],
  output: ["returns", "#34d399"],
  refused: ["refuses", "#fb923c"],
  raised: ["fails with", "#f87171"],
  caught: ["handles", "#a1a1aa"],
  external: ["calls outside", "#fbbf24"],
  call: ["calls", "#f472b6"],
};

const TYPE_WORD = {
  str: "text",
  int: "number",
  float: "number",
  bool: "true or false",
  null: "null",
  absent: "sometimes missing",
  object: "object",
  "object{}": "empty object",
  missing: "missing",
};

export function newFacts(data) {
  // [{who, verb, list: [[name, what it is]]}]: what the code did not say, one line for each
  const short = (q) => `${q.split("<locals>.").pop()}()`,
    groups = new Map();
  for (const fact of data.new) {
    const who = fact.qualname ? short(fact.qualname) : `${data.run.method} ${data.run.route}`,
      k = [fact.file, fact.qualname, fact.kind, fact.number >= 300 && fact.kind === "output" ? fact.number : ""].join(),
      [verb, colour] = FACT_VERB[fact.kind];
    const group =
      groups.get(k) ||
      groups
        .set(k, {
          key: (fact.file || "") + (fact.qualname || ""),
          who,
          verb: fact.kind === "output" && fact.number >= 300 ? `returns (${fact.number})` : verb,
          c: colour,
          unit: { call: "functions", external: "addresses", raised: "errors", caught: "errors" }[fact.kind] || "fields",
          data: fact.kind === "input" || fact.kind === "output",
          list: [],
          at: new Map(),
        })
        .get(k);
    if (group.data) {
      const path = fieldPlace(fact).replace(/^(return|response|body|query)(?=$|[.[{])\.?/, "");
      (group.at.get(path) || group.at.set(path, []).get(path)).push(fact.type);
    } else
      group.list.push(
        fact.kind === "call"
          ? [short(fact.callee), ""]
          : fact.kind === "external"
            ? [place({ host: fact.place, port: fact.number }), ""]
            : fact.kind === "refused"
              ? [fact.place.replace(/^(body|query|path)\./, ""), TYPE_WORD[fact.type] || fact.type.replace(/_/g, " ")]
              : [
                  fact.type.split(".").pop() + (fact.number ? ` ${fact.number}` : ""),
                  fact.place === fact.type ? "" : fact.place,
                ],
      );
  }
  for (const group of groups.values())
    for (const [path, types] of group.at) {
      const inside = [...group.at.keys()].some(
        (q) =>
          q !== path &&
          (path === "" || q.startsWith(path + ".") || q.startsWith(path + "[") || q.startsWith(path + "{")),
      );
      if (
        path.endsWith("[]") &&
        group.at.get(path.slice(0, -2))?.some((type) => /^(list|tuple|set|frozenset)$/.test(type))
      )
        continue; // told with its list
      const items = group.at.get(path + "[]"),
        word = (type) =>
          items && /^(list|tuple|set|frozenset)$/.test(type)
            ? `list of ${[...new Set(items.map((i) => TYPE_WORD[i] || i))].join(", ")}`
            : TYPE_WORD[type] || type,
        all = types.filter((type) => !(inside && !items && /^(object|list|tuple|set|map\[.*)$/.test(type)));
      if (all.length)
        group.list.push([
          path
            .replace(/^\[\]\.?/, "item ")
            .replace(/\[\]/g, "")
            .replace(/\{\}/g, ".*")
            .replace(/%([0-9A-F]{2})/g, (_, code) => String.fromCharCode(parseInt(code, 16)))
            .trim(),
          [...new Set(all)]
            .sort((a, b) => (a === "absent") - (b === "absent"))
            .map((type) => (type === "null" && !path ? "nothing" : word(type)))
            .join(" · "),
        ]);
    }
  const order = [...new Set([...groups.values()].map((group) => group.key))];
  return [...groups.values()]
    .filter((group) => group.list.length)
    .sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key));
}

function runParts(saved) {
  // what the menu of a run shows, and the menu of one function in it
  const pre = (html, err) => `<pre class="val${err ? " err" : ""}">${html}</pre>`,
    named = (name, html) => `<div class="vl">${esc(name)}</div>${pre(html)}`,
    nothing = `<p class="none">Nothing</p>`;
  const step = Object.fromEntries(saved.calls.map((c) => [c.step, c])),
    bare = (qualname) => `${qualname.replace(/\.<locals>/g, "")}()`,
    fn = (i) => (step[i] ? bare(step[i].qualname) : "");
  const run = saved.run,
    news = newFacts(saved);
  const errorRows = (list, at) =>
    list
      .map((error) => {
        const k = `${run.id}:${at}e${error.no}`,
          what = errText(error);
        return (
          fieldLine(
            esc(shortErr(error)),
            esc(what.split("\n")[0].slice(0, 160)),
            error.caught_step != null ? "Handled" : error.escaped ? "Not handled" : "Sent as answer",
            [],
            `fcall${error.caught_step != null ? "" : " bad"}" data-fcall="${k}`,
          ) +
          (runsPage.calls.has(k)
            ? named("Message", esc(what)) +
              (error.statement ? named("Line", esc(error.statement)) : "") +
              (step[error.raised_step] ? named("Raised in", esc(fn(error.raised_step))) : "") +
              (error.caught_step != null ? named("Handled in", esc(fn(error.caught_step))) : "")
            : "")
        );
      })
      .join("");
  const newRows = (list, at) =>
    list
      .map((x, i) => {
        const k = `${run.id}:${at}n${i}`,
          line = (what, cls = "", tail = "") =>
            `<div class="nrow ${cls}"${tail}><b>${esc(x.who)}</b><span style="--c:${x.c}">${x.verb}</span><div>${what}</div></div>`,
          say = ([n, t]) => `${n ? `<b>${esc(n)}</b> ` : ""}<em>${esc(t)}</em>`;
        return x.list.length <= 6
          ? x.list.map((f) => line(say(f))).join("")
          : line(`<b>${x.list.length} ${x.unit}</b>`, "fcall", ` data-fcall="${k}"`) +
              (runsPage.calls.has(k)
                ? x.list.map((f) => `<div class="nrow in"><b></b><span></span><div>${say(f)}</div></div>`).join("")
                : "");
      })
      .join("");
  const ofCall = (c) => {
    // one function of the run: the same menu, for what happened in it
    const at = `${c.step}.`,
      errors = saved.errors.filter((error) => error.raised_step === c.step || error.caught_step === c.step),
      out = saved.external.filter((x) => x.step === c.step),
      calls = saved.calls.filter((x) => x.parent_step === c.step),
      mine = news.filter((x) => x.key === c.file + c.qualname),
      sum = (l, f) => l.reduce((a, x) => a + f(x), 0);
    return menuBox(
      "side",
      [
        ["input", "Input"],
        ["output", "Returned"],
        ["errors", "Errors", errors.length],
        ["external", "External calls", sum(out, (x) => x.times)],
        ["calls", "Calls", calls.length],
        ["new", "New", sum(mine, (x) => x.list.length)],
      ],
      {
        input: () => c.input.map((a) => named(a.name, esc(a.value))).join("") || nothing,
        output: () =>
          c.output != null ? pre(esc(c.output)) : c.items ? pairLine(["Stream", `${c.items} items`]) : nothing,
        errors: () => errorRows(errors, at),
        external: () => out.map((x) => pairLine([place(x), `× ${x.times}`])).join(""),
        calls: () =>
          calls
            .map((x) =>
              pairLine([shortFn(x.qualname), x.duration_us == null ? "Not finished" : ms(x.duration_us / 1000)]),
            )
            .join(""),
        new: () => newRows(mine, at),
      },
    );
  };
  const show = {
    input() {
      // the values in the address, those after the ?, the body
      const parts = [
        ["Path", run.given.path],
        ["Query", run.given.query],
        ["Body", run.given.body],
      ].filter(([, held]) => held != null);
      return parts.length === 1 && parts[0][0] === "Body"
        ? pre(jsonHtml(parts[0][1]))
        : parts.map(([n, t]) => named(n, jsonHtml(t))).join("") || nothing;
    },
    output: () => (run.output ? pre(jsonHtml(run.output)) : nothing),
    errors: () => errorRows(saved.errors, ""),
    external: () => {
      const to = new Map();
      for (const x of saved.external) {
        const k = JSON.stringify([place(x), fn(x.step)]);
        to.set(k, (to.get(k) || 0) + x.times);
      }
      return [...to]
        .map(([k, n]) => {
          const [a, f] = JSON.parse(k);
          return fieldLine(esc(a), esc(f), `× ${n}`);
        })
        .join("");
    },
    graph: () => execGraph(saved),
    new: () => newRows(news, ""),
  };
  const menu = [
    ["input", "Input"],
    ["output", "Returned"],
    ["errors", "Errors", saved.errors.length],
    ["external", "External calls", saved.external.reduce((a, x) => a + x.times, 0)],
    ["graph", "Execution graph", saved.calls.length],
    ["new", "New", news.reduce((a, x) => a + x.list.length, 0)],
  ];
  return { menu, show, ofCall };
}

export const namedValue = (name, text, err) =>
  `<div class="vl">${esc(name)}</div><pre class="val${err ? " err" : ""}">${esc(text)}</pre>`;
