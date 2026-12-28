# Changing OpenHood

One change is one issue, one branch and one pull request. Each version has its branch, such as `0.3.0`, which collects its changes. `master` is the last released version, and always works.

## Steps

1. **Issue.** Open one before writing code. It has three parts:
   - **Change:** what will be different.
   - **Why:** the problem it solves, with an example.
   - **Done when:** what can be checked at the end.
2. **Branch.** From the branch of the version, named with the issue number and a few words: `12-routes-from-app`.
3. **Commits.** Small. The message says what changed: "Routes read from the running app".
4. **Pull request.** Into the branch of the version. It starts with `Closes #12`, then says what changed and how **Done when** was checked.
5. **Merge.** The maintainer reads it, merges it and closes the issue: GitHub closes it alone only when the change reaches `master`.

A typo or a small correction in the documentation of the released version can go straight to `master`.

## From outside the project

1. Open an issue, or comment on an existing one, and wait for an answer before writing code. A typo needs no issue.
2. Fork the repository, and create your branch from the branch of the next version.
3. Open the pull request into that branch, and fill in its description. If it is not finished, open it as a draft.
4. The first time, the CI starts once the maintainer has approved it.
5. When a check is red, open it to see what was expected, and push a correction to the same branch.
6. The maintainer reads the code, may ask for changes, and merges.

## Rules

- **Replace, then remove.** Before removing something, show that its replacement gives the same result.
- **Move or change, not both.** Moving code and changing what it does go in separate pull requests.
- **A bug fix comes with a test** that failed before the fix, and an entry in `docs/testing.md` with an example.
- **Tests are not changed to make them pass.** When the expected behaviour changes, the issue says so.
- **Generic.** Nothing in the package is specific to one library, such as LangGraph or CrewAI.
- **Never a wrong answer.** A call that cannot be linked to its run with certainty is left out, not guessed.
- **The app comes first.** An error in OpenHood never reaches the user's app.

## Where things are

See `AGENTS.md`: how OpenHood works, and which file to open for each kind of change.

## Tests

GitHub runs these on each pull request and every night:

| Workflow | What it tests | File |
|---|---|---|
| Read 88 FastAPI projects | OpenHood reads each app as its `expected.json` says, and changes nothing in it | `projects.yml` |
| Setup of openhood(app) | the call, start and stop, difficult apps, the dashboard's answers | `setup.yml` |
| Test that every request is caught | each request for a route is listed once and described correctly, and the app is not changed; also on hypercorn and uvloop | `requests.yml` |
| Test that every function is recorded | every function that ran is in the graph of its request, under its caller; also on uvloop | `functions.yml` |
| Test that every request is saved | every request that ended is kept as it was recorded: rushes, kills, full disk, damaged file, several workers | `saving.yml` |
| Test the pages of the dashboard | each page shows what the app did, and every button does what it says, in three window sizes | `dashboard.yml` |
| Dashboard pages in a browser | what the pages show for 14 projects | `pages.yml` |

The first six run on Linux with Python 3.12 to 3.15, and with the oldest and the newest FastAPI. A merge requires `Projects: all green`, `Setup: all green`, `Requests: all green`, `Functions: all green`, `Saving: all green`, `Dashboard: all green` and `Pages: 14 projects in a browser`.

Two more run when what they test changes: `Read 88 projects on every FastAPI version` with `pyproject.toml`, and `Security of the workflows` with `.github/`.

The other tests are not in the CI yet: `tests/README.md` says how to run them.

### A test stays right when Python or a library changes

- An expected answer holds only what the project of the test decides: its routes, its names, its files.
- A text that belongs to Python or a library is read during the test. In `expected.json`, `{"from": "documentation"}` means "what the app itself documents".
- Nothing in a test depends on luck: no random value, no current time.
- OpenHood saves runs in the background. A test waits for the run it needs with the functions of `tests/conftest.py`, never with the first answer.

What each set covers: `tests/README.md`.

## Versions

| | Rule | Where |
|---|---|---|
| What users need | a minimum, no maximum | `pyproject.toml` |
| What the tests use | the exact version of every package | `uv.lock` |
| The minimum works | `Oldest FastAPI` installs the lowest versions `pyproject.toml` allows | `projects.yml`, `setup.yml` |
| A new release breaks nothing | `Newest FastAPI`, on each pull request and every night | `projects.yml`, `setup.yml` |
| The exact versions move forward | Dependabot opens a pull request, merged when the tests pass | `.github/dependabot.yml` |

- The minimum goes up only when OpenHood needs it. Change it in `pyproject.toml`, run `uv lock`, and update the text of `README.md` and `documentation/index.md`: `fastapi-versions.yml` then tests every version since.
- A project that uses something newer than the minimum says so with `needs_fastapi` in its `expected.json`, and is skipped before that version.
- OpenHood's own version: fixes only, 0.3.0 → 0.3.1. Something new, changed or removed, or a higher minimum, 0.3 → 0.4, with a line in the release notes.

## Release

1. Every issue of the milestone is closed, and the tests pass.
2. The version changes in `pyproject.toml` (then `uv lock`), and `documentation/about/changelog.md` lists what changed.
3. The maintainer merges the branch of the version into `master`, which also publishes the documentation, then tags the commit (`v0.3.0`) and publishes it on PyPI.
