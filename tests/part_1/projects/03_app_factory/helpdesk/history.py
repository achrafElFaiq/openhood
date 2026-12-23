class ConversationLog:
    def __init__(self) -> None:
        self._messages: dict[str, list[dict]] = {}

    def get(self, conversation_id: str) -> list[dict]:
        return self._messages.get(conversation_id, [])

    def append(self, conversation_id: str, question: str, answer: str) -> None:
        turns = self._messages.setdefault(conversation_id, [])
        turns.append({"role": "user", "content": question})
        turns.append({"role": "assistant", "content": answer})

    def delete(self, conversation_id: str) -> None:
        self._messages.pop(conversation_id, None)
