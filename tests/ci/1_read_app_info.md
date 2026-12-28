# Block 1: read the app's information

**The question:** does OpenHood describe any FastAPI app correctly, without changing it?

## What we check

| Workflow on GitHub | What it proves | How |
|---|---|---|
| **Read 88 FastAPI projects** | Name, routes and parameters are right, none missing, none invented | 88 small apps, each with its right answers written in `expected.json` |
| | The app is not changed | Each app runs without OpenHood, then with it: same documentation, same answers |
| **Setup of openhood(app)** | The line works in every situation | Called twice, port taken, several workers, reload, server killed |
| **Dashboard pages in a browser** | The page shows what was read | 14 of the projects, opened in a real browser |

## Where it runs

Linux, on each pull request:

- Python 3.12, 3.13, 3.14 and 3.15
- the oldest FastAPI we accept, and the newest

A pull request cannot be merged while one of the three is red.

## What is not checked

- Mac and Windows
- What happens when a route is called: that is block 2

## To know more

- [Every project, in one sentence](../part_1/TESTED.md)
- [What block 1 must do](../part_1/SPEC.md)
