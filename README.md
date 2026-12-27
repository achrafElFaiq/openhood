<p align="center"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/docs/logo.png" alt="OpenHood" width="420"></p>

OpenHood is a development tool for FastAPI applications. It shows every request your app handles as a graph of the functions it ran, the values they passed and the outside calls they made. It helps you monitor and debug your API while it runs, and builds a map of your API automatically.

<p align="center"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/demo.gif" alt="A request run from the dashboard, its execution graph, the error of a function, two runs compared, the overview and the map"></p>

**Documentation:** https://achrafelfaiq.github.io/openhood/

## Getting started

```bash
pip install openhood  # requires Python 3.12 and FastAPI 0.143.5, or later
```

```python
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app)
```

```bash
uvicorn main:app
# [openhood] http://127.0.0.1:8770  <- open this address in your browser
```

## The four views

**[Overview](https://achrafelfaiq.github.io/openhood/views/overview/)**: health of the whole app at a glance.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/overview-dark.png"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/overview-light.png" alt="Overview"></picture>

**[API](https://achrafelfaiq.github.io/openhood/views/api/)**: send a request and follow its execution.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/api-run-dark.png"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/api-run-light.png" alt="API"></picture>

**[Map](https://achrafelfaiq.github.io/openhood/views/map/)**: cartography based on previous runs.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/map-dark.png"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/map-light.png" alt="Map"></picture>

**[Runs](https://achrafelfaiq.github.io/openhood/views/runs/)**: saved requests, their details and comparison.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/runs-graph-dark.png"><img src="https://raw.githubusercontent.com/achrafElFaiq/openhood/master/documentation/assets/shots/runs-graph-light.png" alt="Runs"></picture>

## Licence

MIT. The dashboard includes the IBM Plex fonts, under the SIL Open Font License 1.1.
