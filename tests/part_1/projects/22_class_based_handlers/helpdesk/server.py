from fastapi import FastAPI

from helpdesk.controllers import ArticleController, TicketController
from helpdesk.services.stats import StatsService
from helpdesk.services.summaries import Summarizer
from helpdesk.services.tickets import TicketService

tickets = TicketService(Summarizer(model="gpt-4o-mini"))
stats = StatsService(tickets)

app = FastAPI(title="Helpdesk")
app.include_router(TicketController(tickets).router)
app.include_router(ArticleController().router, prefix="/kb")

app.get("/stats/open")(stats.open_count)
app.add_api_route("/stats/by-team", stats.by_team, methods=["GET"])
app.add_api_route("/about", StatsService.about)
