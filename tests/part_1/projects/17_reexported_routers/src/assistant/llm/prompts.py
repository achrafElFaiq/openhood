SYSTEM = "You are a helpful assistant. Answer briefly."


def with_system(messages: list[dict]) -> list[dict]:
    return [{"role": "system", "content": SYSTEM}, *messages]
