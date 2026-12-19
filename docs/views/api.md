# API view

A Swagger-like page, where you can also run a route and watch what your code does, step by step.

The page has two states:
- **Documentation:** the route list is a big card that fills the page.
- **Run:** the route list becomes a sidebar on the left, and the run's graph takes the rest of the page.

The card slides from one state to the other.

---

## 1. Route list

### Where the data comes from
- **The routes:** what FastAPI holds once the app has started.
- **Their documentation:** the app's own `openapi.json`. Anything it doesn't cover comes from reading the code.

### Top of the list
- **‹ button** (only in Run state): goes back to the documentation of the route that ran. Whatever was typed in the form is kept.
- **Filter routes:** a text search over the method, path, file, tags and summary. It also filters the Schemas section.

### Groups
- Routes are grouped by their **first tag**, in the order the app declares its tags.
- Each group heading shows the tag name, the tag's description if there is one, and the number of routes in the group.
- Routes without a tag go under **No tag**, at the end.
- If no route has a tag, there are no headings.
- If the filter matches nothing, the list says "Nothing matches."

### One route card (closed)
| Element | Content |
|---|---|
| Method tag | GET / POST / PUT / PATCH / DELETE / WEBSOCKET, each with its own colour |
| Path | the full path, e.g. `/chat/stream` |
| Summary | the summary someone wrote. If FastAPI made it from the function name, the first line of the description is shown instead |
| Source | `handler() · file.py` |
| Chevron | opens and closes the card |
| Deprecated | the card is shown faded |

### One route card (open)
**a. Run form** (only when the app is running and the route isn't a WebSocket)
- **Parameters:** one field per path, query, header or cookie parameter, plus auth.
  - Each field shows its name, "required" in red when needed, where it goes (path / query / header / cookie / authorization bearer or basic), its type, its limits (≥, max length, pattern…), and its description.
  - The input depends on the field:
    - a dropdown for enums and booleans;
    - a file picker for uploads (several files when it's a list);
    - a hidden field for secrets;
    - text for everything else.
  - "No parameters" when there are none.
- **Request body:**
  - The header says "required" when needed, plus the media type when it isn't JSON.
  - Two tabs:
    - **Example Value:** an editable text area, already filled with the declared example, else the default, else an empty value that fits the schema;
    - **Schema:** the schema tree.
  - A form body shows one field per form field instead.
- **Play button** (green, top right of the form): runs the route. While it runs, it turns into **Stop**.
- **Errors before sending:**
  - "x is required";
  - "The body is not valid JSON: …".
- **Response** (after a run):
  - the status code, coloured (2xx green, 3xx blue, 4xx orange, 5xx red), and the time taken;
  - the body as coloured JSON, or "No body";
  - when the request failed, the error text.

**b. Documentation**
- The title and description someone wrote. Text in backticks is shown as code.
- Chips, when they apply:
  - "deprecated";
  - "hidden in Swagger";
  - "router not included in an app".
- **Responses:** one block per status code, with:
  - its description;
  - "No body", or the media type;
  - "Type not declared" when there's no schema;
  - otherwise the Example Value / Schema tabs.
- **OpenAPI extra:** any extra OpenAPI data the route declares, as JSON.
- If the app isn't running, a **Parameters** section shows the inputs as documentation only.

### Schemas section (bottom of the list)
- All models from `openapi.json`, with a count.
- Each row shows the name and its type in one line. It opens to show its fields.
- **Each field shows:**
  - its name and "required";
  - its type, written in one line (`array<X>`, `A | B`, `object<string, X>`, format);
  - its notes: "one of …", the default, limits, the example, "deprecated", and its description.
- **Large and nested models:**
  - A field that holds another model opens on it. Models inside are only drawn when opened, so a model that contains itself still works.
  - A long list shows its first 10 rows, then a "Show N more" button.

---

## 2. Run graph (Run state)

### How it's built
- It comes **only from the run itself**: nothing is taken from reading the code.
- It is drawn **live** while the route runs. Cards appear one by one in the order the functions started, with a short pause between them so you can follow along.
- **One card per function.** The same function called from several places is still one card.

### Cards
| Card | Shows |
|---|---|
| Route (first card, pink) | `METHOD /path`, then `status · time` or "running". Red if the status is ≥ 400 or the request failed |
| Function | `name()`, then its time. If it ran several times: `N × · longest time`. "running" / "not finished" while busy or if stopped |
| Library box | "LIBRARY" + package name (e.g. langgraph). It appears when your function called another of your functions **through** a library: a black box between the two |

**On each function card:**
- **Order number** (a circle on the right): one more than everything that had to finish before it. Calls that overlap get the same number. A card that ran several times shows `3·9`, or `3·9+` for three or more.
- **External tag** (yellow, top left): the function sent something over the network.
- **States:**
  - ran: green outline;
  - running: blue;
  - error: red.

### Links
- From caller to callee, or caller → library box → callee.
- Clicking a card lights up its links.

### Moving around
- **Drag** the background to move the graph. The **wheel** zooms.
- **Buttons** at the bottom right: **−**, **+**, and **⛶** (fit the whole graph).
- **Camera:**
  - It follows the drawing until you move it yourself.
  - Clicking a card only shifts the view if the card is out of sight.
  - Clicking the background un-lights the card and closes the panel.

---

## 3. Function panel (right side, after clicking a function card)

This panel is about **this run only**: nothing in it describes the function in general.

**Header**
- the colour dot and `name()`;
- `Run at HH:MM:SS · file:lines`;
- **‹** to go back to the previous panel, and **×** to close.

### a. Execution card
| Row | Content |
|---|---|
| Call picker | when the function ran several times: buttons 1, 2, 3… (up to 60). Everything below shows the picked call |
| Time | how long that call took, or "Running" / "Not finished" |
| Ran | N times in this run |
| Function calls | how many of your functions this call called |
| External calls | the addresses it reached (e.g. `localhost:8890`), or 0 |
| Error | the error it ended with (first line), in red |
| Handled errors | every error raised and caught inside it: `Type: message · line N` |

### b. Code card
- The function's code, with syntax colours and line numbers.
- **Lines that ran:** a green background, which stays when you scroll sideways.
- **Lines that sent something out:** marked with the address.
- **Variables:** cyan, always lightly highlighted. Hovering one:
  - highlights every other place it appears;
  - opens a floating box with its **value at that line**, i.e. right after that statement ran.
  - **What the box says, depending on the line:**
    - On a loop line, every pass is listed: `pass 1, 2…`.
    - On the `def` line, it shows the value it was called with ("when it was called").
    - On a line that didn't run: "this line did not run".
- **Calls to your own functions:** violet.
  - Hovering one shows that call's time, the arguments it got, and what it returned.
  - Clicking one opens that function's panel, on that exact call.
  - Several calls on one line are listed.
- **Calls through a library:** a violet tag at the end of the line: `package · N calls`.
- **The floating box:**
  - It stays inside the panel, on the side with more room, with an arrow pointing to the word.
  - It closes on scroll, or when the mouse leaves.

### c. External calls card (only if it reached the network)
- One row per line that reached out: the address, the line number, and `X sent · Y back`.
- Opening a row shows:
  - **Sent:** the full request (HTTP method, path, headers, then the body as formatted JSON);
  - **Received:** the full reply (status, headers, body).
- How the content is shown:
  - Secrets are hidden (`Authorization: •••`).
  - Gzip and chunked replies are decoded.
- When the call was made by code written in C (e.g. psycopg to Postgres), the row only says "content not seen: sent by code written in C". The address and line are still shown.

### d. Returned / Raised / Yielded card
- **Returned:** the value it returned.
- **Raised:** the full error text, in red.
- **Yielded** (a generator): "N items".

### Other panels
- **A model** opened from a type (purple link):
  - its doc and its fields or values;
  - **Routes:** which routes use it, as input or as output;
  - **Part of:** the other models that contain it;
  - its code.
  - **‹** returns to the panel you came from.
- **A library box:**
  - **Called from:** the cards that called into it;
  - **Functions it ran:** your functions it called.
  - This panel still uses the old style.
- **The route card:** clicking it opens no panel.

---

## 4. Limits of what is recorded
- **Loops:** the first 20 passes are kept per statement.
- **Long values:** cut.
- **Function calls:** the first 5,000 per run are kept.
- **Network content:** up to about 256 KB per call.
- **What can't be seen:**
  - sent or received content of libraries written in C;
  - changes made outside the function and never used in it.
- **External calls that can be missed:** those of a library written in C whose connection Python cannot see (gRPC, for example).
- **With uvloop:** the address of each call is shown, not its content.
- **Objects:** their empty fields (`None`, `[]`, `{}`) are left out.
- **Secrets:** hidden by their name, then wherever the same value goes in the run. A number, a value under 8 characters, or a plain word under 16 letters, is hidden under its own name only.
