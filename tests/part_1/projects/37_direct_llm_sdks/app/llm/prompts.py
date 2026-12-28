SYSTEM = "You answer customer tickets for an online shop."


def build_messages(subject: str, body: str) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM}]
    messages.append({"role": "user", "content": f"{subject}\n\n{body}"})
    return messages


def transcript(messages: list[str]) -> str:
    return "\n---\n".join(messages)
