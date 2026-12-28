# Where runs are stored

OpenHood saves runs in one SQLite file per app, on the machine where the app runs. Two apps of the same project, such as `main.py` and `admin.py`, have separate runs. The file is never inside your project, so it cannot end up in git or in a Docker image.

| System | Folder |
|---|---|
| macOS | `~/Library/Application Support/openhood/` |
| Linux | `~/.local/state/openhood/` (or `$XDG_STATE_HOME/openhood/`) |
| Windows | `%LOCALAPPDATA%\openhood\` |

Inside, each project has its own folder with a `runs.db` file. The exact path is shown at the bottom of the [Runs](../views/runs.md) page.

## Common questions

**How do I store runs somewhere else?**
Set `OPENHOOD_DATA` to a folder.

**How do I keep nothing on disk?**
Runs are always saved. To keep none after a restart, set `OPENHOOD_DATA` to a temporary folder.

**How many runs are kept?**
The last 10,000. Older ones are deleted first.

**How do I clear everything?**
Stop the app and delete the project's folder shown on the Runs page.

**Are there JSON files?**
No. Request bodies, answers and values are saved as JSON text inside `runs.db`.

**Can I query it myself?**
Yes, with any SQLite client. The tables are described in [`openhood/storage/schema.sql`](https://github.com/achrafElFaiq/openhood/blob/master/openhood/storage/schema.sql).
