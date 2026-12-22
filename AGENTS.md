# For coding agents

OpenHood is a development tool for FastAPI. `openhood(app)` records each request while the app runs, and shows the functions it ran, their values and the outside calls they made. It shows what really ran.

- **How to change it:** `CONTRIBUTING.md`. Follow it for every change.
- **Step by step:** the skill in `.claude/skills/update-openhood/SKILL.md`. If your tool does not load skills, read it as a document.
- **How it is tested, and known bugs:** `tests/README.md` and `docs/testing.md`.

## Limits

- Ask the maintainer before pushing, merging, publishing, or creating or closing an issue.
- Never publish on PyPI, and never ask for a token.
- No line in commits or pull requests that credits an AI tool.
- Work only on what the issue says. Report anything else you find, without fixing it.
