# API

The API view lists your app's routes and their documentation, as Swagger UI does. You can send a request to any route and follow its execution: the functions it called, in order, with their values and the outside calls they made.

Routes that come from a library, such as a ready-made login router, are listed too, with the name of their module.

![](../assets/shots/api-light.png#only-light){ .shot }
![](../assets/shots/api-dark.png#only-dark){ .shot }

## The route list

Routes are grouped by their first tag, in the order your app declares its tags. Routes without a tag come last, under **No tag**.

Each route shows its method, path, summary, and the function and file behind it. Click it to open it.

**Filter routes** searches methods, paths, files, tags and summaries.

The documentation is your app's own `openapi.json`: parameters, request body, responses and schemas, as Swagger would show them.
The **Schemas** section at the bottom lists every model.

## Run a route

1. Open a route.
2. Fill the parameters and the body. The body starts with an example that fits its schema.
3. Press the green **▶** button.

The request goes through your real app: middleware, dependencies, database and outside services included.

!!! warning
    Running a route does what that route does. A route that sends an email or charges a card will do it.

Missing required fields and invalid JSON are reported before anything is sent. While a run is going, **▶** becomes **Stop**.

## Execution graph

The route list moves to the left and the graph of the run fills the page. Cards appear as your functions run.

![](../assets/shots/api-run-light.png#only-light){ .shot }
![](../assets/shots/api-run-dark.png#only-dark){ .shot }

| On the graph | Meaning |
|---|---|
| Pink card | The route: method, path, status and time. Red if it failed. |
| Blue card | One of your functions, with its time. `2 × · 0.3 ms`: ran twice, the longest took 0.3 ms. |
| Number | The order it ran in. Calls that overlap share a number. `3·7`: ran at steps 3 and 7. |
| **External** | This function called an outside address. |
| Green or red outline | Finished, or ended with an error. Blue: still running. |
| Black **library** box | Your function called another of yours through a library. |

Only your project's own functions appear. Library code is hidden, except as library boxes.

**Drag** to move, **scroll** to zoom, **⛶** to fit. **‹** at the top of the list brings back the route's documentation, with what you typed.

## Function panel

Click a card. A panel opens on the right, about this call only.

![](../assets/shots/api-panel-light.png#only-light){ .shot }
![](../assets/shots/api-panel-dark.png#only-dark){ .shot }

| Part | Shows |
|---|---|
| **Execution** | Its time, how many times it ran, the functions it called, the outside addresses, and any error it raised or handled. If it ran several times, pick the call with the numbered buttons. |
| **Code** | The function, with the lines that ran in green. |
| **External calls** | Each outside call: address and line. Open one to see the full request sent and the answer received. |
| **Returned** | What it returned. **Raised** if it failed, **Yielded** for a generator. |

In the code:

- **Hover a variable** to see its value right after that line ran. In a loop, every pass is listed.
- **Hover a call** to one of your functions to see what it received and returned. **Click** it to open that function, on that call.

!!! note
    Long values are cut, and loops keep their first 20 passes. See [Limits](../about/limits.md).
