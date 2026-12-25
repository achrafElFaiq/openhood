// The OpenAPI document: types, examples, responses.
import { jsonHtml } from "./code.js";
import { capped, esc, fieldLine, oneLine, statusTextColour } from "./html.js";
import { LIVE } from "./server.js";

export const deref = (schema) => {
  while (schema?.$ref)
    schema = schema.$ref
      .slice(2)
      .split("/")
      .reduce((at, key) => at?.[key.replace(/~1/g, "/").replace(/~0/g, "~")], LIVE.openapi);
  return schema || {};
};

const pathOf = (r) => LIVE.openapi?.paths?.[r.full_path.replace(/:\w+}/g, "}")]; // {name:path} is written {name} there

export const operationOf = (r) => pathOf(r)?.[r.method.toLowerCase()];

export const refName = (ref) => ref.split("/").pop();

// the type of a schema in one line; the models it names; what else is said about it
export function typeOf(x) {
  if (!x || x === true) return "any";
  if (x.$ref) return refName(x.$ref);
  const any = x.anyOf || x.oneOf;
  if (any) return any.map(typeOf).join(" | ");
  if (x.allOf) return x.allOf.map(typeOf).join(" & ");
  if (x.const !== undefined) return JSON.stringify(x.const);
  if (x.type === "array")
    return x.prefixItems ? `[${x.prefixItems.map(typeOf).join(", ")}]` : `array<${typeOf(x.items)}>`;
  if (x.type === "object" && typeof x.additionalProperties === "object")
    return `object<string, ${typeOf(x.additionalProperties)}>`;
  return (
    [].concat(x.type || (x.properties ? "object" : x.enum ? "enum" : "any")).join(" | ") +
    (x.format ? ` (${x.format})` : "")
  );
}

function modelsIn(x, out = new Set()) {
  if (!x || typeof x !== "object") return out;
  if (x.$ref) {
    const y = deref(x);
    if (y.properties || y.allOf || y.anyOf || y.oneOf || y.items) out.add(x.$ref);
    return out;
  }
  for (const y of [
    ...(x.anyOf || []),
    ...(x.oneOf || []),
    ...(x.allOf || []),
    ...(x.prefixItems || []),
    x.items,
    x.additionalProperties,
  ])
    modelsIn(y, out);
  return out;
}

const BOUNDS = {
  minimum: "≥",
  exclusiveMinimum: ">",
  maximum: "≤",
  exclusiveMaximum: "<",
  multipleOf: "multiple of",
  minLength: "min length",
  maxLength: "max length",
  minItems: "min items",
  maxItems: "max items",
  pattern: "pattern",
};

export function notesOf(x) {
  const all = [x, ...(x.anyOf || x.oneOf || [])].map((y) => (y.$ref ? { ...deref(y), ...y } : y)),
    got = (k) => all.find((y) => y[k] !== undefined)?.[k];
  return [
    [
      got("enum") && `one of ${got("enum").map(oneLine).join(", ")}`,
      x.default !== undefined && `default ${JSON.stringify(x.default)}`,
      ...Object.entries(BOUNDS).map(([k, t]) => got(k) !== undefined && `${t} ${got(k)}`),
      x.example !== undefined && `example ${oneLine(x.example)}`,
      x.examples?.length && `example ${oneLine(x.examples[0])}`,
      x.deprecated && "deprecated",
    ]
      .filter(Boolean)
      .join(" · "),
    x.description,
  ];
}

// a field; one that holds models opens on them, and they are only written when opened: a model may contain itself
function schemaRow(name, x, required) {
  const line = fieldLine(`${esc(name)}${required ? "<i>required</i>" : ""}`, esc(typeOf(x)), "", notesOf(x)),
    refs = [...modelsIn(x)];
  return refs.length
    ? `<details class="sf"><summary>${line}</summary><div class="kids" data-refs="${esc(JSON.stringify(refs))}"></div></details>`
    : line + (x.properties ? `<div class="kids">${schemaFields(x)}</div>` : "");
}

export function schemaFields(schema) {
  const x = deref(schema),
    all = [x, ...(x.allOf || []).map(deref)],
    need = new Set(all.flatMap((y) => y.required || [])),
    props = Object.assign({}, ...all.map((y) => y.properties));
  const rows = Object.entries(props).map(([k, v]) => schemaRow(k, v, need.has(k)));
  return rows.length ? capped(rows) : fieldLine("", esc(typeOf(x)), "", notesOf(x));
}

export const schemaTree = (x) => {
  const refs = [...modelsIn(x)];
  return (
    `<div class="st">${esc(typeOf(x))}</div>` +
    (refs.length
      ? refs
          .map((f) => (refs.length > 1 ? `<div class="st">${esc(refName(f))}</div>` : "") + schemaFields({ $ref: f }))
          .join("")
      : x.properties
        ? schemaFields(x)
        : notesOf(x).some(Boolean)
          ? fieldLine("", "", "", notesOf(x))
          : "")
  );
};

const exampleOf = (c) =>
  c.example ??
  Object.values(c.examples || {})[0]?.value ??
  sampleOf((c.schema?.anyOf || c.schema?.oneOf)?.find((x) => x.type !== "null") || c.schema);

export const twoTabs = (one, two) =>
  `<div class="ex"><nav><button type="button" data-ex>Example Value</button><button type="button" data-ex="alt">Schema</button></nav>${one}<div class="sch">${two}</div></div>`;

export function responsesOf(operation) {
  return Object.entries(operation.responses || {})
    .map(([code, x0]) => {
      const x = deref(x0),
        kinds = Object.entries(x.content || {});
      return `<div class="resp" style="--k:${statusTextColour(code)}"><b>${esc(code)}</b><div><p class="nop">${esc(x.description || "")}${kinds.length ? "" : `<span class="mt">No body</span>`}</p>${kinds
        .map(([kind, content]) => {
          const isJsonType = /[/+]json$/.test(kind),
            known = content.schema && Object.keys(content.schema).some((k) => k !== "title"),
            label =
              isJsonType && kinds.length === 1
                ? ""
                : `<p class="nop"><span class="mt" style="margin:0">${esc(kind)}</span></p>`;
          return (
            label +
            (!known && content.example === undefined && !content.examples
              ? `<p class="nop" style="padding-top:0">Type not declared</p>`
              : twoTabs(
                  `<pre class="val one">${isJsonType ? jsonHtml(JSON.stringify(exampleOf(content))) : esc(oneLine(exampleOf(content)))}</pre>`,
                  schemaTree(content.schema || {}),
                ))
          );
        })
        .join("")}</div></div>`;
    })
    .join("");
}

function sampleOf(schema, depth = 0) {
  // a value that fits a schema: its example or default, else an empty one
  const x = deref(schema);
  if (x.example !== undefined) return x.example;
  if (x.examples?.length) return x.examples[0];
  if (x.default !== undefined) return x.default;
  if (x.const !== undefined) return x.const;
  if (x.enum) return x.enum[0];
  const any = x.anyOf || x.oneOf;
  if (any) return any.some((y) => y.type === "null") ? null : sampleOf(any[0], depth);
  if (x.allOf) return Object.assign({}, ...x.allOf.map((y) => sampleOf(y, depth)));
  if (x.type === "object" || x.properties)
    return depth > 5
      ? {}
      : Object.fromEntries(Object.entries(x.properties || {}).map(([k, v]) => [k, sampleOf(v, depth + 1)]));
  if (x.type === "array") return depth > 5 || !x.items ? [] : [sampleOf(x.items, depth + 1)];
  return (
    {
      integer: x.minimum ?? 0,
      number: x.minimum ?? 0,
      boolean: true,
      string:
        {
          "date-time": "2026-01-01T00:00:00Z",
          date: "2026-01-01",
          time: "00:00:00",
          email: "user@example.com",
          uri: "https://example.com",
          uuid: "3fa85f64-5717-4562-b3fc-2c963f66afa6",
        }[x.format] || "string",
    }[x.type] ?? null
  );
}

// the fields of a request: from the app's OpenAPI, else from what the route asks for
export function requestOf(route) {
  const doc = pathOf(route),
    operation = doc?.[route.method.toLowerCase()],
    fields = [];
  if (!operation) {
    for (const [, name] of route.full_path.matchAll(/{(\w+)(?::\w+)?}/g))
      fields.push({ in: "path", name, required: true, schema: {} });
    for (const f of route.docs.parameters)
      if (f.in !== "path") fields.push({ in: f.in, name: f.name, required: f.required, schema: {} });
    if (route.docs.body)
      fields.push({
        in: "body",
        name: "body",
        required: route.docs.body.required,
        media: route.docs.body.media_type,
        schema: {},
        value: "",
      });
    else if (route.docs.any_body && /POST|PUT|PATCH/.test(route.method))
      fields.push({ in: "body", name: "body", media: "text/plain", any: true, schema: {}, value: "" });
    return fields;
  }
  for (const parameter of [...(doc.parameters || []), ...(operation.parameters || [])].map(deref))
    fields.push({
      in: parameter.in,
      name: parameter.name,
      required: parameter.required,
      says: parameter.description,
      raw: parameter.schema,
      schema: deref(parameter.schema),
      value: parameter.example ?? parameter.schema?.default ?? deref(parameter.schema).default ?? "",
    });
  const auth = new Set((operation.security || LIVE.openapi.security || []).flatMap((x) => Object.keys(x)));
  for (const k of auth) {
    const x = deref(LIVE.openapi.components?.securitySchemes?.[k]);
    if (x.type === "apiKey") fields.push({ in: x.in, name: x.name, secret: true, schema: {} });
    else if (x.type === "http" && x.scheme === "basic")
      fields.push({ in: "auth", how: "basic", name: "user:password", secret: true, schema: {} });
    else fields.push({ in: "auth", how: "bearer", name: "token", secret: true, schema: {} });
  }
  const body = deref(operation.requestBody),
    [media, c] = Object.entries(body.content || {})[0] || [];
  if (media && /form/.test(media)) {
    const x = deref(c.schema);
    for (const [k, v] of Object.entries(x.properties || {})) {
      const f = deref(v),
        items = deref(f.items),
        bin = (y) => y.format === "binary" || y.contentMediaType;
      fields.push({
        in: "form",
        media,
        name: k,
        required: (x.required || []).includes(k),
        raw: v,
        schema: f,
        file: bin(f) || bin(items) || (f.anyOf || []).some(bin),
        many: bin(items),
        value: v.default ?? f.default ?? "",
      });
    }
  } else if (media) {
    const v = c.example ?? Object.values(c.examples || {})[0]?.value ?? sampleOf(c.schema);
    fields.push({
      in: "body",
      name: "body",
      media,
      required: body.required,
      schema: {},
      value: /json/.test(media) ? JSON.stringify(v, null, 2) : typeof v === "string" ? v : "",
    });
  }
  return fields;
}
