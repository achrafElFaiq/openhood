"""GPT Researcher with `openhood(app)` as documented, no `root` option: which folder is taken as the project, and what is lost."""
from scen_gptr import *
d = work("gptr_root"); log = stub(20354, d); p = app("gptr", "openhood", 20352, d, env(20354, d, "openhood"), oh=20353); print("ready after", ready(20353), "s")
check("project folder found without the `root` option", "apps/gptr", os.path.relpath(http(20353, "GET", "/api/graph")[1]["root"], HERE))
http(20352, "POST", "/api/chat", MSG("please search the web")); s = saved(20353, runs(20353, 1)[0][0]["id"]); out = http(20352, "POST", "/report/", REP); r = saved(20353, runs(20353, 2)[0][1]["id"])
check("/api/chat shows functions of the gpt_researcher package (Config.__init__ runs at each chat)", True, "Config.__init__" in [c["qualname"] for c in s["calls"]])
check("/report/ shows its 663 function calls", 663, len(r["calls"]))
finish("gptr_root")
