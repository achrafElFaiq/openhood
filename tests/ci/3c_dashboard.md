# Block 3c: the dashboard

**The question:** does each page show exactly what the app did, and does every button do what it says?

```
runs.db  ->  dashboard  ->  Overview, API, Map, Runs, Compare
```

## What is checked

| Check | Red when |
|---|---|
| What is shown | a number, a value, a name or an arrow is missing, wrong or invented |
| Every button, click, hover and drag | it does something else than the spec says |
| New requests while a page is open | one is missing or there twice, or what is being read moves |
| Many at once | 300 requests, 300 routes, 200 functions: one is missing, or cannot be reached |
| Strange content | a text is read as HTML, or a value is changed |
| The app stops, and comes back | the page is emptied, or stays behind |
| Three window sizes, light and dark | a text covers another one, or is cut with no way to read it |
| The console of the browser | there is an error |

## How

Real apps, and a real browser with no window. The test sends the requests, so it knows what the page must show. It waits for a fact, never for a number of seconds.

What each page must do: [spec](../part_3c/spec/). Each test in one line: [TESTED.md](../part_3c/TESTED.md).

```bash
uv sync --no-editable --group tests --group browser
uv run --no-sync playwright install chromium
uv run --no-sync pytest tests/part_3c
```

## Not checked here

What is recorded (block 3a) and what is kept (block 3b). Only Chromium is used.
