from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ModelReply:
    text: str
    provider: str
    model: str


class ModelProvider(Protocol):
    """Provider contract. Model output must always be treated as untrusted."""

    async def generate(self, *, system: str, prompt: str) -> ModelReply:
        ...
