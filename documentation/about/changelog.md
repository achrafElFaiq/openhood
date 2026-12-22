# Release notes

The changes in each version of OpenHood.

## 0.3.0

Not released yet.

- Removed: `openhood(app, enabled=False)`. Use `if ...: openhood(app)`, or `OPENHOOD=0` in the environment.
- Removed: `openhood(app, save=False)`. To keep no run after a restart, set `OPENHOOD_DATA` to a temporary folder.

## 0.2.0

First release on PyPI.

- Overview, API, Map and Runs views.
- Runs saved in SQLite, outside the project.
- Compare two runs.
- Secrets hidden by name and by form.

## Licence

MIT. The dashboard includes the IBM Plex fonts, under the SIL Open Font License 1.1.
