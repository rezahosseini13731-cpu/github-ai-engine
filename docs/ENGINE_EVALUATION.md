# Coding-engine evaluation: OpenHands SDK vs OpenCode

**Status: desk review and package/import smoke tests passed; no engine selected, no coding-task benchmark completed, and no engine connected to a real repository.**

Research snapshot: 2026-12-21. Versions below are pinned evaluation targets, not production dependency choices.

## OpenHands Software Agent SDK

- Native Python SDK, plus TypeScript and REST interfaces.
- Current PyPI version observed: `openhands-sdk==1.73.1`; requires Python 3.12 or later.
- Provides agents, conversations, tools, workspaces, event logs, persistence, and remote Agent Server communication.
- `LocalConversation` runs in-process; `RemoteConversation` communicates with Agent Server over HTTP/WebSocket.
- Important security caveat: OpenHands SDK V1 makes sandboxing optional. Local execution is not an isolation boundary. For this product, only a remote workspace backed by a separate disposable container/VM is acceptable.
- MIT license at the reviewed upstream repository.

Primary references:
- https://github.com/OpenHands/software-agent-sdk
- https://docs.openhands.dev/sdk/arch/design
- https://docs.openhands.dev/sdk/arch/conversation
- https://pypi.org/project/openhands-sdk/

## OpenCode

- Current OpenCode V2 CLI observed: `@opencode/cli==2.6.4`.
- Current embedded TypeScript SDK observed: `@opencode/sdk==2.6.4`.
- SDK can host OpenCode in-process inside a TypeScript application, with sessions, event streaming, plugins, and worktree operations.
- For our Python/FastAPI control plane, integration requires a separate Node/Bun runtime service, a subprocess/ACP boundary, or another explicit bridge; it is not a native Python library.
- Supports built-in and custom agents, subagents, plugins, and granular tool permissions/policies.
- Security caveat: tool permissions and policies are application controls, not an OS-level sandbox. The default build agent has broad access; external isolation remains mandatory.
- MIT license at the reviewed upstream repository.

Primary references:
- https://github.com/anomalyco/opencode
- https://opencode.ai/docs/build/sdk/
- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/policies/
- https://www.npmjs.com/package/@opencode/cli
- https://www.npmjs.com/package/@opencode/sdk

## Preliminary comparison

| Criterion | OpenHands SDK | OpenCode |
|---|---|---|
| Fit with FastAPI/Python | Native Python SDK | TypeScript SDK or CLI/ACP sidecar |
| Remote execution boundary | Native RemoteConversation/Agent Server model | Must run the host/CLI inside our own isolated runtime |
| Isolation by default | No; V1 local execution is in-process | No; tool policies are not OS isolation |
| Agent customization | Python agent/tool/workspace composition | Built-in/custom agents, subagents and plugins |
| Event/state model | Conversation state and append-only event log | Sessions and streamed events |
| Dependency footprint | Large Python dependency tree | Separate Node/Bun runtime and package graph |
| License | MIT | MIT |
| Evaluation target | `openhands-sdk==1.73.1` | `@opencode/cli==2.6.4`, `@opencode/sdk==2.6.4` |

## Preliminary recommendation

**OpenHands SDK is the leading candidate for the first controlled integration**, because the control plane is Python/FastAPI and OpenHands offers a native Python API plus a remote Agent Server/workspace abstraction.

This is not a final selection. Its V1 default is not sandboxed, so we must explicitly configure remote disposable workspaces. OpenCode remains a serious alternative if its task success, reliability, or operating cost is materially better; it must run behind a separate Node/ACP runtime boundary and the same external sandbox.

Do not embed either engine in the FastAPI process for untrusted code execution. The API process must never host generated shell commands or repository code.

## Smoke-test evidence

- Runtime candidate smoke run #36 passed on commit `d4fcb339d34ca0bb42a3b75d93228a753be5124d`: pinned OpenHands SDK installation/import and OpenCode CLI/SDK installation/import.
- This confirms package availability and importability only. It does not prove task success, model compatibility, workspace isolation, or production suitability.

## Required head-to-head test

Use synthetic repositories only. Pin both engine versions. Give both candidates identical task descriptions, model/provider settings where supported, workspace snapshots, resource limits, network policy, timeouts, and acceptance tests.

Measure:
- task completion and independent test pass rate;
- patch correctness, regression rate, and unnecessary changes;
- tool-call reliability, retries, and recovery from malformed outputs;
- latency, token use, and estimated cost;
- Cloudflare GLM-4.7-Flash compatibility;
- workspace escape, network egress, and secret-exposure resistance;
- cancellation, timeout handling, reproducibility, and cleanup;
- operational complexity and resource footprint.

### Isolation test requirements

- Run each candidate in a fresh disposable environment.
- No host home directory, Docker socket, control-plane environment, GitHub App private key, or production credential may be mounted.
- Default network is disabled; any required egress must pass through an explicit allowlist proxy.
- Read-only root filesystem, non-root UID, dropped Linux capabilities, seccomp/AppArmor profile, CPU/memory/PID/time limits.
- Workspace is the only writable mount; cleanup is verified after every run.
- The sandbox host must be separate from the FastAPI control plane. Rootless Docker or a stronger VM/microVM boundary must be evaluated before deployment.

No production repository, customer data, or production credentials may enter this benchmark.
