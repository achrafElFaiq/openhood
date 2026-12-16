import aiohttp


class Registry:
    def __init__(self):
        self._devices = {}

    def get(self, serial):
        return self._devices.get(serial)

    def put(self, serial, config):
        self._devices[serial] = config

    async def push(self, serial):
        async with aiohttp.ClientSession() as session:
            async with session.post(f"http://{serial}.devices.test/config", json=self.get(serial)) as reply:
                return {"delivered": reply.status == 200}


_registry = Registry()


def registry():
    return _registry
