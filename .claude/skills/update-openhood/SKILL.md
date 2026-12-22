---
name: update-openhood
description: Change the OpenHood package - fix a bug, add, change or remove a feature, or work on a GitHub issue of this repository. Use before editing anything in openhood/, tests/ or documentation/.
---

# Update OpenHood

`CONTRIBUTING.md` has the rules. This is the order to apply them in.

## 1. Understand

1. Read `CONTRIBUTING.md` and the issue: `gh issue view NUMBER`.
2. No issue? Write one with **Change**, **Why** and **Done when**, show it to the maintainer, and create it once they agree.
3. Read the code concerned and everything that uses it. Search the whole repository for each name you will change, `dashboard/static/page.js` included.
4. Say in a few lines what you will change, what could break, and what you are unsure of. If the issue is wrong or incomplete, say so before writing code.

## 2. Prepare

1. Check that `git status` is clean. If it is not, ask: the changes may be the maintainer's.
2. Create the branch from the one of the version (the issue's milestone): `git switch -c NUMBER-few-words 0.3.0`.

## 3. Change

- Do only what the issue says.
- To replace something: add the new way, compare both on the same apps, then remove the old way.
- For a bug: write its test first, run that test alone and see it fail.
- In `recording/`, the code runs inside the user's own functions. Never call a method, property or `__repr__` of their objects.
- In the dashboard: labels and facts only, sizes from shared variables, light and dark themes.

## 4. Check

1. Try the change on `docs/example`. The full test sets are for the CI: do not run them here, and do not change a test to make it pass.
2. For a visible change, open the page and look at it: light, dark, a wide and a narrow window.
3. Go through **Done when**, point by point.
4. Update what describes the change: `documentation/`, the release notes, `docs/testing.md` for a bug.

## 5. Hand over

1. Show the maintainer what changed, what was checked and how, and what was not checked.
2. Ask before pushing and opening the pull request. It goes into the branch of the version, and starts with `Closes #NUMBER`.
3. Leave the merge and the release to the maintainer.
