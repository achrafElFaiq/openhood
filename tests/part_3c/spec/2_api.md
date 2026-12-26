# API

The routes of the app with their documentation, as Swagger UI shows them. Any route can be run from here, and its execution is drawn: the functions it called, in order, with their values and the outside calls they made.

## User stories

| | As a developer | I expect |
|---|---|---|
| 1 | I look for a route | I find it by its path, method, tag, file or summary |
| 2 | I open a route | what it takes and what it answers, as in Swagger UI |
| 3 | I run it | the same answer as with `curl`, and the graph of what happened |
| 4 | I click a function | what it received, the lines that ran, the value of its variables, what it returned |
| 5 | A run fails | I see where, and which error |

## The list of the routes

- Each route: method, path, summary (nothing when it only repeats the name of the function; without one, the first line of its description), its function and its file.
- Grouped by first tag, in the order the app declares its tags, with the description of the tag and the number of routes. Routes without a tag come last, under **No tag**. No heading at all when no route of the app has a tag.
- A deprecated route says so. So does one that Swagger hides.
- Routes of a library are listed too, with the name of their module.
- **Schemas**, at the bottom: every model of the OpenAPI document. Click one to see its fields; a field that holds a model opens in turn, also when a model contains itself.

| You do | You get |
|---|---|
| Type in **Filter routes** | Only the routes and the schemas that match, whatever the case. `Nothing matches.` when no route does |
| Empty the filter | All of them again |
| Click a route | It opens, and the one that was open closes |
| Click it again | It closes |
| **Show N more**, under a long list | The rest of the list. It becomes **Show less** |
| **Example Value** / **Schema** | One or the other |

## The form of a route

**What it asks** comes from the OpenAPI document of the app: one field for each parameter (path, query, header, cookie), with its type, limits and description; the body; the fields of a form; the credentials (`Bearer`, basic, API key).

| Case | Expected |
|---|---|
| Required parameter | It says `required` |
| Parameter with a default | The field starts with it |
| `enum`, `bool` | A list to choose from, with an empty choice when it is not required |
| JSON body | A text that starts with an example that fits the schema: valid JSON, all the fields. The app's own example when it gives one |
| Form with a file | A button to choose a file; several when the route takes a list |
| Password, token, API key, `SecretStr` | What is typed is hidden |
| No parameter | `No parameters` |
| WebSocket | Its parameters, and no **▶** |

What was typed stays when another route or another page is opened, and after the run.

## Running a route

| You do | You get |
|---|---|
| **▶** | The request is sent through the real app: middleware, dependencies, everything. The list moves to the left, the graph takes the page |
| Enter in a field, Ctrl or ⌘ + Enter in the body | The same |
| **▶** with an empty required field | `NAME is required`. Nothing is sent |
| **▶** with a wrong JSON body | `The body is not valid JSON`, and why. Nothing is sent |
| **▶** while the route runs (it has become **Stop**) | The run stops. The route says `not finished` |
| **▶** again after the end | A new run replaces the graph |

What the app receives is exactly what was typed: accents, emoji, spaces, `/`, `&`, `+`, `%`, line breaks, several values of a list (separated by commas), files byte by byte.

**Response**, under the form: the status, the time, the body (JSON laid out, any other text as it is, `No body` when empty), the error when the app raised one.

A number is shown as the app wrote it: `6.0`, `12345678901234567890`. Of a longer answer, the first 200,000 bytes, and the page says so.

If the app stops during a run, the page says that the connection was lost, what was running is `not finished`, and works again when the app is back.

## The graph

| On it | Means |
|---|---|
| Pink card | The route, with its status and time. Red outline when it failed |
| Blue card | A function of the project, `price()`, with its time. `2 × · 0.3 ms`: it ran twice, the longest took 0.3 ms |
| Number on a card | The order. Calls that overlap in time share a number. `3·7`: it ran at steps 3 and 7. `3·7+`: and later too |
| **External** | It called an outside address |
| Green, red or orange outline | It finished, it ended with an error, it is still running |
| **library** box | A function of the project was called through this library |
| Arrow | Who called whom. An arrow that goes back: recursion |

- One card for a function, however many times it ran and whoever called it. Every function that ran is there; no other one is.
- Callers on the left, what they call on the right. No card over another.
- At the end, the whole graph is in sight.

| You do | You get |
|---|---|
| Drag beside the cards | The graph moves |
| Wheel | It gets bigger or smaller, around the pointer |
| **+**, **−** | The same, around the middle |
| **⛶** | The whole graph in sight |
| Click a card of a function | Its panel, on the right; its links stand out |
| Click beside the cards | The panel closes |
| **‹**, at the top of the list | The documentation of the route again, with what was typed |
| **API**, in the top bar, once more | The same |

## The panel of a function

Title: the name of the function (`Cart.total()` for a method), the time of the run, its file and lines.

| Part | Shows |
|---|---|
| **Execution** | Its time, how many times it ran, how many functions it called, the outside addresses, the error it raised, the errors it handled with their line. When it ran several times, one numbered button for each call (the first 60, then `of 150`): a click shows that call in the whole panel |
| **Code** | Its code, with its real line numbers, and the lines that ran in green |
| **External calls** | Each one: address and line. Open it to read what was sent and what came back |
| **Returned** | What it returned. **Raised** and the error when it failed. **Yielded** and the number of items for a generator |

In the code:

| You do | You get |
|---|---|
| Put the pointer on a variable | Its value just after this line ran; for an argument on the line of `def`, what it was at the call. In a loop, one numbered button for each pass, the last one shown. Only the first 20 passes are kept: the box then says `first 20 passes`, and shows the 20th |
| Put the pointer on a call to a function of the project | Its time, what it received, what it returned or raised. One button for each when the line made several |
| Click this call | The panel of that function, on that very call |
| **‹** in the panel | The panel before, on the call it was on |
| **×** | The panel closes |

The box with the value stays open while the pointer goes onto it, and closes when the pointer leaves. It is never outside the window.

## Special cases

| Case | Expected |
|---|---|
| The OpenAPI document of the app fails | The page says why. The routes are listed and can still be run, with the fields known from the app |
| No route | `Nothing matches.`, no error |
| A route that calls none of the project's functions but itself | The pink card and one blue card |
| Answer 204 | `No body` |
| Answer of 1 MB, image, stream | Shown or described; the page stays usable |
| A function called 1,000 times | One card, `1000 ×` |
| 200 different functions | All on the graph, none over another |
| Recursion | One card, with an arrow to itself |
| Functions running at the same time (`asyncio.gather`, threads) | Each once, with the same number when they overlap |
| A background task | It is on the graph |
| Two runs started one after the other, quickly | The graph is the one of the last run, with nothing of the first |
| Another request reaches the app during the run | Nothing of it on this graph |
