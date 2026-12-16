import logging

logger = logging.getLogger(__name__)


class AllProvidersFailed(RuntimeError):
    pass


class LLMGateway:
    def __init__(self, primary, fallbacks: list):
        self.primary = primary
        self.fallbacks = fallbacks

    async def complete(self, prompt: str) -> str:
        for provider in (self.primary, *self.fallbacks):
            try:
                return await provider.complete(prompt)
            except Exception:
                logger.warning("provider %s failed", type(provider).__name__)
        raise AllProvidersFailed("no provider answered")

    def stream(self, prompt: str):
        return self.primary.stream(prompt)
