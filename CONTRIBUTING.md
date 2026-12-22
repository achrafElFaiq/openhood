# Changing OpenHood

One change is one issue, one branch and one pull request. `master` always works.

## Steps

1. **Issue.** Open one before writing code. It has three parts:
   - **Change:** what will be different.
   - **Why:** the problem it solves, with an example.
   - **Done when:** what can be checked at the end.
2. **Branch.** From `master`, named with the issue number and a few words: `12-routes-from-app`.
3. **Commits.** Small. The message says what changed: "Routes read from the running app".
4. **Pull request.** It starts with `Closes #12`, then says what changed and how **Done when** was checked.
5. **Merge.** The maintainer reads it and merges it.

A typo or a small correction in the documentation can go straight to `master`.

## Rules

- **Replace, then remove.** Before removing something, show that its replacement gives the same result.
- **Move or change, not both.** Moving code and changing what it does go in separate pull requests.
- **A bug fix comes with a test** that failed before the fix, and an entry in `docs/testing.md` with an example.
- **Tests are not changed to make them pass.** When the expected behaviour changes, the issue says so.
- **Generic.** Nothing in the package is specific to one library, such as LangGraph or CrewAI.
- **Never a wrong answer.** A call that cannot be linked to its run with certainty is left out, not guessed.
- **The app comes first.** An error in OpenHood never reaches the user's app.

## Where things are

| Folder | Content |
|---|---|
| `openhood/app.py` | `openhood(app)`: starts, stops, follows each request |
| `openhood/recording/` | functions, values and outside calls of a request |
| `openhood/storage/` | the SQLite file: writes the runs, answers the dashboard |
| `openhood/dashboard/` | the server and the page |
| `openhood/frameworks/` | the routes of the app |
| `openhood/analysis/` | reads the project's code |
| `documentation/` | the documentation site |
| `tests/`, `test_projects/` | the tests, and the small apps they use |

## Tests

The tests will run in CI on each pull request, and a pull request is merged when they pass. Nobody has to run them by hand. The CI is not set up yet.

What each set covers: `tests/README.md`.

## Release

1. Every issue of the milestone is closed, and the tests pass.
2. The version changes in `pyproject.toml`, and `documentation/about/changelog.md` lists what changed.
3. The maintainer tags the commit (`v0.3.0`) and publishes it on PyPI.

Removing or changing something users rely on needs a new minor version (0.2 → 0.3) and a line in the release notes.
