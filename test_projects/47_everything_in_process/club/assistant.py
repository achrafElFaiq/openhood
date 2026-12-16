import re
from types import SimpleNamespace

RULES = {r"\blate\b": "Late games cost one euro per day.", r"\blost\b": "Please contact the front desk."}


class Completions:
    def create(self, *, model: str, messages: list[dict]) -> SimpleNamespace:
        question = messages[-1]["content"].lower()
        text = next((a for p, a in RULES.items() if re.search(p, question)), "Ask us on site.")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class Assistant:
    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=Completions())


openai = Assistant()


def reply(question: str) -> str:
    completion = openai.chat.completions.create(
        model="club-rules", messages=[{"role": "user", "content": question}]
    )
    return completion.choices[0].message.content
