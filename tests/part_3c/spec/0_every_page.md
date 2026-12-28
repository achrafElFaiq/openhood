# Block 3c: the dashboard

What the pages must show and do, for someone who has never seen OpenHood. It is the reference for the tests.

**In one sentence: the dashboard shows exactly what was recorded, and every button does what it says.**

```python
app = FastAPI(title="Shop", version="1.2")
openhood(app)        # prints "[openhood] http://127.0.0.1:8770": the address of the dashboard
```

A **run** is one request the app received, with the functions of the project it called. Runs come from the dashboard or from anywhere else (`curl`, a browser, a front end).

One file for each page: [Overview](1_overview.md), [API](2_api.md), [Runs and Compare](3_runs.md), [Map](4_map.md). This one is what they share.

## The top bar

| You do | You get |
|---|---|
| Open the address | The **Overview** page. The title of the tab holds the name of the project |
| Click **Overview**, **API**, **Map** or **Runs** | That page. Its tab is the only one marked as open |
| Look for **Compare** | It is there only after two runs were compared. Its **×** closes it |
| Click the moon or the sun | The page turns dark or light. The choice is kept after a reload, and for the next visit |
| Open the dashboard for the first time | The theme of the system |

## Always true, on every page

1. **Nothing invented, nothing missing.** Numbers, names, values and times are those of the runs.
2. **It follows.** A request sent while a page is open shows on it by itself, without a reload. What the user opened, picked, typed or scrolled stays as it was.
3. **Text is text.** A title, a path, a value or an error with `<script>`, `<b>`, `&`, quotes, emoji, Arabic or 10,000 characters is shown as written. It never becomes part of the page.
4. **Nothing breaks in silence.** No error in the console of the browser, whatever is clicked, in any order, and also when clicked twice or very fast.
5. **The app stops.** What was on the page stays on it: it does not turn into zeros or into an empty page. When the app is back at the same address, the page follows again.
6. **It fits.** From 1024 × 768 to 2560 × 1440: no text over another, no button out of reach, no part cut without a way to see it (scroll, or the whole text under the pointer). Light and dark.
7. **Two pages open at once** both follow, and what is clicked in one changes nothing in the other.
8. **Times** are in the time zone of the browser, 24 hours. A run of today shows its time; an older one shows its day too. `5 min ago` stays true while the page is open, also when no request comes in.
9. **Durations**: `<0.1 ms`, `0.4 ms` (under 10 ms: one decimal), `12 ms`, `1.25 s`, `12.5 s`.

## Colours

| | |
|---|---|
| Method | GET green, POST blue, PUT and PATCH amber, DELETE red, WEBSOCKET violet |
| Status | 2xx green, 3xx blue, 4xx orange, 5xx red |
