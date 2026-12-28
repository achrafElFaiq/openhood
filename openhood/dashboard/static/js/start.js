// Starts the page: theme, tabs, first page.
import { showCompare } from "./compare.js";
import { $ } from "./html.js";
import { renderFlow } from "./live_graph.js";
import { showMap } from "./map.js";
import { keepOverview, showOverview } from "./overview.js";
import { showApi } from "./routes.js";
import { showRuns } from "./runs.js";
import { APP } from "./server.js";
import { comparePage } from "./state.js";

document.title = `${APP.project} · openhood`;

$("#theme-toggle").onclick = () => {
  const t = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = t;
  localStorage.setItem("cba-theme", t);
};

$("#topbar .tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-view]");
  if (!b) return;
  if (e.target.closest("[data-cclose]")) {
    b.hidden = true;
    comparePage.d = [];
    comparePage.picks = [null, null];
    if (!b.classList.contains("on")) return;
    document.body.classList.remove("cv");
    return showRuns();
  }
  if (b.dataset.view === "compare") return showCompare();
  document.body.classList.remove("rv", "mv", "cv");
  if (b.dataset.view === "runs") return showRuns();
  if (b.dataset.view === "map") return showMap();
  b.dataset.view === "overview" ? showOverview() : showApi();
});

renderFlow();

keepOverview();

// index.html noted what was clicked before this file was there
$("#topbar").removeEventListener("click", noteClick);
for (const button of earlyClicks) button.click();
