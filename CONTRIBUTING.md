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

The CI (`.github/workflows/tests.yml`) runs the tests of part 1, setup and reading the app, on each pull request. A pull request is merged when they pass. The other tests are not in the CI yet: `tests/README.md` says how to run them.

OpenHood supports FastAPI from the version in `pyproject.toml`. On each pull request the CI tests that version and the one in `tests/part_1/requirements.txt`, and every night the newest one. `.github/workflows/fastapi-versions.yml` tests every version in between: it runs when the required version changes, or by hand. A project that uses something newer says so with `needs_fastapi` in its `expected.json`, and is skipped before that version.

What each set covers: `tests/README.md`.

## Release

1. Every issue of the milestone is closed, and the tests pass.
2. The version changes in `pyproject.toml`, and `documentation/about/changelog.md` lists what changed.
3. The maintainer merges the branch of the version into `master`, which also publishes the documentation, then tags the commit (`v0.3.0`) and publishes it on PyPI.

Removing or changing something users rely on needs a new minor version (0.2 → 0.3) and a line in the release notes.
