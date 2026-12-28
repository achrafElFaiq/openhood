// What the page asks the app.

export const LIVE = await (await fetch("/api/live")).json(); // the OpenAPI document of the app

export const APP = await (await fetch("/api/app")).json(); // what the app says about itself

export const ask = (url) =>
  fetch(url)
    .then((x) => (x.ok ? x.json() : null))
    .catch(() => null); // null: the app does not answer, or does not know it

export const post = (url, data) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }).then(
    (x) => {
      if (!x.ok) throw new Error(`The app answered ${x.status} to the dashboard`);
      return x.json();
    },
  );
