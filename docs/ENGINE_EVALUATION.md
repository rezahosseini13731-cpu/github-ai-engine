# Coding-engine evaluation: OpenHands SDK vs OpenCode

**Status: preliminary desk review only. No engine has been selected or installed.**

## OpenHands Software Agent SDK

- Python SDK plus REST/WebSocket Agent Server.
- Provides agents, conversations, tools, workspaces, events, and security-policy concepts.
- Supports local workspaces and remote/ephemeral workspaces, including Docker- and Kubernetes-oriented execution.
- The SDK architecture separates agent behavior from workspace/runtime and application concerns.
- MIT license at the reviewed upstream repository.

Primary references:
- https://github.com/OpenHands/software-agent-sdk
- https://docs.openhands.dev/sdk/arch/overview
- https://docs.openhands.dev/sdk/arch/design
- https://github.com/OpenHands/software-agent-sdk/blob/main/LICENSE

## OpenCode

- TypeScript/JavaScript-oriented coding agent with an embeddable SDK and HTTP client/server interfaces.
- Supports custom agents, plugins, tools, and permission rules.
- Its own security documentation explicitly says the permission system is not a security sandbox; true isolation requires running it inside Docker or a VM.
- MIT license at the reviewed upstream repository.

Primary references:
- https://opencode.ai/docs/build/sdk
- https://opencode.ai/docs/permissions
- https://github.com/anomalyco/opencode/security
- https://github.com/anomalyco/opencode/blob/dev/LICENSE

## Preliminary fit for this product

| Criterion | OpenHands SDK | OpenCode |
|---|---|---|
| Native Python integration | Strong | Requires a Node/Bun sidecar or service boundary |
| FastAPI control-plane fit | Strong | Integrate through SDK/service API |
| Workspace abstraction | Native workspace packages | Worktree/session model |
| Isolation | Docker/remote workspace options; must configure explicitly | Not provided by its permission prompts; must wrap in external Docker/VM |
| Agent customization | Python SDK tools and agents | Custom agents and plugins |
| License | MIT | MIT |
| Initial integration complexity | Lower for a Python-first control plane | Higher due to runtime/language boundary |

## Current recommendation

Run both candidates in a disposable benchmark harness before selecting. OpenHands is the leading candidate for the first integration because the control plane is Python/FastAPI and OpenHands exposes Python SDK and workspace abstractions. This is a hypothesis, not a final selection.

OpenCode remains a valid candidate if its tool quality, model compatibility, latency, or task completion rate is materially better in the same controlled tests. Regardless of engine, the execution environment must be isolated externally and must not inherit control-plane or GitHub App secrets.

## Required head-to-head test

Use synthetic repositories only. Give both engines identical tasks, model/provider settings where supported, resource limits, network policy, timeout, and acceptance tests. Measure:
- task completion and test pass rate;
- patch quality and regression rate;
- tool-call reliability and recovery from failures;
- latency and token/cost use;
- ability to work with Cloudflare GLM-4.7-Flash;
- filesystem/network isolation and secret-exfiltration resistance;
- reproducibility and cancellation behavior.

No production repository, customer data, or production credentials may enter this benchmark.
