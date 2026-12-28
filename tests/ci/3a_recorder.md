# Block 3a: the recorder

**The question:** is every function that ran for a request in its graph, under the right caller, and is the app left unchanged?

```
request  ->  route  ->  find_book  ->  open_shelf
                    ->  format_title
```

## What is checked

| Check | Red when |
|---|---|
| Every function is there | one is missing or invented |
| Its caller | the arrow starts from another function |
| Its request | it is in the graph of another request |
| Inputs, outputs, errors | they are not the ones of that moment |
| Secrets | a known secret is readable somewhere in the dashboard |
| The app is not changed | another answer, another order, an object kept in memory |

## How

Each small app writes down which function ran and who called it. This is compared with the graph.

| Set | Content |
|---|---|
| Small projects | one per risk: tasks, threads, generators, errors, queues, middlewares... |
| Many at once | the same routes, all at the same time |
| Workers | started by one request, they work for another one |
| Combinations | 1,914 small graphs: caller x way of starting x callee x ending |

The rules: [SPEC.md](../part_3a/SPEC.md). Each test in one line: [TESTED.md](../part_3a/TESTED.md).

```bash
python tests/part_3a/run.py
```

## Not checked here

How a run is saved, and how the pages draw it.
