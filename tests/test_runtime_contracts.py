from decimal import Decimal

import pytest

from app.runtime.contracts import (
    RuntimeCapabilities, RuntimeRegistry, RuntimeRequest, RuntimeResult,
)


class FakeRuntime:
    name = "fake"
    capabilities = RuntimeCapabilities(
        supports_cancellation=True,
        streams_events=False,
        enforces_network_policy=True,
        workspace_isolation="test-only",
    )

    async def run(self, request: RuntimeRequest) -> RuntimeResult:
        return RuntimeResult(
            status="succeeded",
            summary="synthetic",
            changed_paths=("README.md",),
            input_tokens=10,
            output_tokens=5,
            cost_usd=Decimal("0.01"),
            exit_code=0,
        )

    async def cancel(self, task_id: str) -> bool:
        return True


def test_runtime_registry_requires_explicit_registration() -> None:
    registry = RuntimeRegistry()
    with pytest.raises(LookupError):
        registry.get("openhands")
    runtime = FakeRuntime()
    registry.register(runtime)
    assert registry.get("FAKE") is runtime
    assert registry.names() == ("fake",)
    with pytest.raises(ValueError):
        registry.register(runtime)
