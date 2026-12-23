from dataclasses import dataclass, field


@dataclass
class UsageLog:
    entries: list[dict] = field(default_factory=list)

    def create(self, *, model: str, tokens: int) -> None:
        self.entries.append({"model": model, "tokens": tokens})

    def total(self) -> int:
        return sum(entry["tokens"] for entry in self.entries)


completions = UsageLog()
