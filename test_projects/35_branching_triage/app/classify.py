from langchain_openai import ChatOpenAI

model = ChatOpenAI(model="gpt-4o-mini", api_key="test-key", temperature=0)

KEYWORDS = {"refund": "billing", "invoice": "billing", "down": "outage", "crash": "bug"}


def by_keyword(text: str) -> str | None:
    for word in text.lower().split():
        if word in KEYWORDS:
            return KEYWORDS.get(word)
    return None


async def by_model(text: str) -> str:
    try:
        answer = await model.ainvoke(f"Classify as billing, outage, bug or question: {text}")
    except TimeoutError:
        return fallback(text)
    return normalise(answer.content)


def normalise(label: str) -> str:
    return label.strip().lower()


def fallback(text: str) -> str:
    return "question" if text.endswith("?") else "other"
