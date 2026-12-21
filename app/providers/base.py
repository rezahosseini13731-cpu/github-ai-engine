from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ModelReply:
    text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: Decimal | None = None


class ModelProvider(Protocol):
    """Provider contract. Model output must always be treated as untrusted."""

    async def generate(self, *, system: str, prompt: str) -> ModelReply:
        ...
