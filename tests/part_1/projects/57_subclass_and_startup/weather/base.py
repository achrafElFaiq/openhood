from fastapi import FastAPI


class ServiceApp(FastAPI):
    """An app of the company: every service has a ping route."""

    def __init__(self, service: str, **options):
        super().__init__(title=f"{service} service", version="7.0", **options)
        self.service = service
        self.add_api_route("/ping", self.ping, tags=["base"])

    async def ping(self):
        """Say that the service is alive."""
        return self.service
