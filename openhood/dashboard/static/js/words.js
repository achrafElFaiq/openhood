// Times, errors and addresses, in words.
import { where } from "./html.js";

export const dayTime = (us) => {
  const [time, day] = timeAndDay(us);
  return day === "Today" ? time : `${day}, ${time.slice(0, 5)}`;
};

export const ago = (us) => {
  const seconds = Math.max(0, (Date.now() - us / 1000) / 1000);
  return seconds < 60
    ? "just now"
    : seconds < 3600
      ? `${Math.floor(seconds / 60)} min ago`
      : seconds < 86400
        ? `${Math.floor(seconds / 3600)} h ago`
        : `${Math.floor(seconds / 86400)} d ago`;
};

export const since = (us) => `<span data-since="${us}">${ago(us)}</span>`;

export function refreshAges() {
  for (const el of document.querySelectorAll("[data-since]")) el.textContent = ago(+el.dataset.since);
}

export const ms = (t) =>
  t == null
    ? ""
    : t >= 999.5
      ? `${(t / 1000).toFixed(t >= 9995 ? 1 : 2)} s`
      : t >= 9.95
        ? `${Math.round(t)} ms`
        : t >= 0.1
          ? `${t.toFixed(1)} ms`
          : "<0.1 ms";

export const timeAndDay = (us) => {
  const date = new Date(us / 1000),
    time = date.toLocaleTimeString([], { hourCycle: "h23" });
  return date.toDateString() === new Date().toDateString()
    ? [time, "Today"]
    : [time, date.toLocaleDateString([], { day: "numeric", month: "short" })];
};

export const place = (address) => (address.port ? `${address.host}:${address.port}` : address.host),
  shortErr = (address) => address.exception.split(".").pop() + (address.code ? ` ${address.code}` : "");

export const errText = (error) => {
  const own = error.exception.split(".").pop() + ": ",
    text = error.message || "";
  return text.startsWith(own) ? text.slice(own.length) : text;
};

export const shortFn = (q) => `${q.split("<locals>.").pop()}()`;

export const runAt = (run, n) =>
  `Run at ${new Date(run.at).toLocaleTimeString([], { hourCycle: "h23" })} · ${where(n)}`;
