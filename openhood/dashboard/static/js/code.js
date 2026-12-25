// Python code and JSON, coloured.
import { esc } from "./html.js";

const PYTHON_KEYWORDS = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case".split(
    " ",
  ),
);

const PYTHON_BUILTINS = new Set(
  "print len range str int float bool dict list set tuple type isinstance super open enumerate zip map filter sorted min max sum any all getattr setattr hasattr object Exception self cls".split(
    " ",
  ),
);

export function highlightPy(src) {
  const pattern =
    /("""[\s\S]*?"""|'''[\s\S]*?'''|[rbfuRBFU]{0,2}"(?:\\.|[^"\\\n])*"|[rbfuRBFU]{0,2}'(?:\\.|[^'\\\n])*')|(#[^\n]*)|(@[\w.]+)|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_]\w*)\b/g;
  let out = "",
    last = 0,
    match;
  while ((match = pattern.exec(src))) {
    out += esc(src.slice(last, match.index));
    last = pattern.lastIndex;
    const [t, str, com, dec, num, word] = match;
    out += str
      ? `<span class="tk-s">${esc(t)}</span>`
      : com
        ? `<span class="tk-c">${esc(t)}</span>`
        : dec
          ? `<span class="tk-d">${esc(t)}</span>`
          : num
            ? `<span class="tk-n">${esc(t)}</span>`
            : PYTHON_KEYWORDS.has(word)
              ? `<span class="tk-k">${esc(t)}</span>`
              : PYTHON_BUILTINS.has(word)
                ? `<span class="tk-b">${esc(t)}</span>`
                : esc(t);
  }
  out += esc(src.slice(last));
  const lines = [],
    openSpans = [];
  for (const line of out.split("\n")) {
    let l = openSpans.map((c) => `<span class="${c}">`).join("") + line;
    for (const mm of line.matchAll(/<span class="([^"]+)">|<\/span>/g)) mm[1] ? openSpans.push(mm[1]) : openSpans.pop();
    l += "</span>".repeat(openSpans.length);
    lines.push(`<span class="l">${l || " "}</span>`);
  }
  return lines.join("");
}

export const codeBox = (file, line, src) =>
  src.trim()
    ? `<h3>Code <span class="h3n">${esc(file)}:${line}</span></h3><pre class="code" style="--start:${line - 1}">${highlightPy(src.replace(/\s+$/, ""))}</pre>`
    : "";

function layOut(text) {
  // the lines of a JSON, two spaces a level. Its numbers stay as written: 6.0 and 12345678901234567890 are not numbers of JavaScript
  JSON.parse(text); // fails when it is not JSON
  const parts = text.match(/"[^"\\]*(?:\\.[^"\\]*)*"|[{}[\],:]|[^\s{}[\],:"]+/g),
    lines = [""];
  let depth = 0;
  const write = (part) => {
      lines[lines.length - 1] += part;
    },
    newLine = () => lines.push("  ".repeat(depth));
  parts.forEach((part, i) => {
    const opens = part === "{" || part === "[",
      closes = part === "}" || part === "]",
      isEmpty = opens ? /[}\]]/.test(parts[i + 1]) && parts[i + 1].length === 1 : /^[{[]$/.test(parts[i - 1]);
    if (closes && !isEmpty) {
      depth--;
      newLine();
    }
    write(part === ":" ? ": " : part[0] === '"' ? JSON.stringify(JSON.parse(part)) : part);
    if (opens && !isEmpty) {
      depth++;
      newLine();
    }
    if (part === ",") newLine();
  });
  return lines;
}

export function jsonHtml(text) {
  // JSON laid out and coloured, a long line continuing under its own start; any other text as it is
  let lines;
  try {
    lines = layOut(text);
  } catch {
    return esc(text);
  }
  const colour = (line) =>
    line
      .split(/("(?:[^"\\]|\\.)*"(?:: )?)/)
      .map((t, i) =>
        i % 2
          ? t.endsWith(": ")
            ? `<span class="jk">${esc(t.slice(0, -2))}</span>: `
            : `<span class="js">${esc(t)}</span>`
          : esc(t).replace(
              /-?\d[\d.eE+-]*|true|false|null/g,
              (x) => `<span class="${/\d/.test(x) ? "jn" : "jb"}">${x}</span>`,
            ),
      )
      .join("");
  return lines.map((l) => `<span class="jl" style="--d:${l.search(/\S/)}">${colour(l)}</span>`).join("");
}
