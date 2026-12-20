from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class RuntimeCapabilities:
    supports_cancellation: bool
    streams_events: bool
    enforces_network_policy: bool
    workspace_isolation: str


@dataclass(frozen=True)
class RuntimeRequest:
    task_id: str
    project_id: str
    workspace_id: str
    instructions: str
    timeout_seconds: int
    max_tokens: int | None
    max_cost_usd: Decimal | None


@dataclass(frozen=True)
class RuntimeResult:
    status: str
    summary: str
    changed_paths: tuple[str, ...]
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    exit_code: int | None
    diagnostics: str | None = None


class RuntimeAdapter(Protocol):
    name: str
    capabilities: RuntimeCapabilities

    async def run(self, request: RuntimeRequest) -> RuntimeResult:
        ...

    async def cancel(self, task_id: str) -> bool:
        ...


class RuntimeRegistry:
    """Explicit runtime registration; no implicit or unsafe default engine."""

    def __init__(self) -> None:
        self._adapters: dict[str, RuntimeAdapter] = {}

    def register(self, adapter: RuntimeAdapter) -> None:
        name = adapter.name.strip().lower()
        if not name or name in self._adapters:
            raise ValueError("Runtime name is empty or already registered")
        self._adapters[name] = adapter

    def get(self, name: str) -> RuntimeAdapter:
        key = name.strip().lower()
        try:
            return self._adapters[key]
        except KeyError as exc:
            raise LookupError(f"Runtime is not registered: {key}") from exc

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))
