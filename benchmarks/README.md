# OpenHands vs OpenCode benchmark

**Current state: isolated benchmark harness implemented; live candidate runs have not yet been executed.**

This benchmark uses only a synthetic Python package. It does not clone, mount, or access HOSSEINI REAL ESTATE, any real project repository, customer information, or property data. The harness is separate from the FastAPI control plane.

## Frozen comparison

Both candidates receive the same prompt and starter fixture in three fresh workspaces each:

- Task: implement `tasks/text-metrics.md`.
- Fixture: `fixtures/text-metrics/`.
- Independent acceptance tests: `evaluator/test_text_metrics.py` (not mounted into candidate containers).
- Model: Cloudflare Workers AI `@cf/zai-org/glm-4.7-flash` (131,072-token context; function calling and reasoning supported).
- Gateway: the deployed HOSSEINI runtime credential gateway, using a short-lived run-scoped token.
- OpenHands: `openhands-sdk==1.73.1` and `openhands-tools==1.73.1`.
- OpenCode: CLI `@opencode/cli@2.6.5`.
- Three independent repetitions per candidate, with a fresh workspace and container for each repetition; each workspace starts as the same deterministic clean local Git commit (fixed branch, author, message, and timestamp).
- Candidate jobs run on separate `ubuntu-24.04` GitHub-hosted VMs.

The live gateway smoke test passed on 2026-12-21:
- Workflow run: `50772933452`.
- Model: `@cf/zai-org/glm-4.7-flash`.
- HTTP 200; response marker validated.
- Usage: 12 prompt tokens, 153 completion tokens, 165 total tokens, 5.6352 neurons.

## Isolation design

The candidate agent does not run in the control-plane process or on a developer workstation.

1. Each candidate job gets a fresh GitHub-hosted standard VM. The two candidate jobs are separate jobs and therefore separate VMs. The benchmark deliberately does not use `ubuntu-slim`.
2. Each agent runs as UID 10001 in a disposable Docker container with a read-only root filesystem, dropped Linux capabilities, `no-new-privileges`, PID/memory/CPU limits, and bounded tmpfs storage for its workspace.
3. The agent container has no host mounts, no Docker socket, no GitHub credentials, no Cloudflare credentials, no OIDC token, no host home directory, and no evaluator files.
4. The agent shares a network namespace with a tiny proxy sidecar that itself uses `--network none`. The sidecar mounts only a host-created Unix socket. The agent can reach the proxy on loopback; it has no external route, DNS, metadata-service route, or direct host socket.
5. The runner-side broker accepts only `POST /v1/chat/completions`, a single allowlisted model, a dummy local credential, bounded request/response sizes, text-only messages, function tools only, no server-side web search/audio, and a 512-token per-request output cap. The actual short-lived gateway token exists only in the trusted broker process. The broker forwards only to the fixed HOSSEINI runtime gateway.
6. The deployed Worker independently enforces the run token, exact GitHub OIDC workflow identity, model allowlist, expiry, request count, aggregate token budget, a 2 MiB cumulative input ceiling per candidate run, per-request input-size limit, and response-size limit. Cumulative input exhaustion returns HTTP 413 (non-retryable); request/token budget exhaustion remains HTTP 429.
7. Candidate output is copied out only after the agent container stops. The host inspects file types, rejects symlinks/special files/oversized output, and copies only a safe candidate source file.
8. The evaluator runs in a separate no-network container with a read-only root filesystem, no credentials, and only the candidate source mounted read-only. The runner host never imports or executes untrusted candidate code.

The isolation probe checks:
- non-root UID;
- absence of GitHub, OIDC, Cloudflare, run-token, and Docker-socket access;
- read-only root filesystem and writable synthetic workspace;
- blocked public internet, external DNS, and cloud metadata address;
- only the local broker health endpoint is reachable;
- unapproved gateway routes and model IDs are rejected.

This is a layered benchmark boundary, not a claim that Docker alone is a VM or that container/kernel escapes are impossible. The outer GitHub-hosted VM is disposable and contains no production data or repository-write credential. No real project is mounted into it.

## Budgets and measurements

- One run-scoped token per candidate job, 60-minute expiry.
- Up to 24 model requests, 12,000 reserved output tokens, and 2 MiB cumulative request input per candidate job.
- Broker clamps each completion request to 512 output tokens.
- Each repetition has a 10-minute agent execution timeout.
- Each candidate job has a 45-minute overall timeout.
- Metrics: acceptance tests passed/failed, patch scope compliance, safe-output status, agent exit status, duration, request count, HTTP failures, prompt/completion/total tokens, neurons, and request latency.

Neurons and token counts are reported as usage measurements. The summary also calculates an indicative estimate from Cloudflare's published model rates checked 2026-12-21 ($0.0605 per million input tokens and $0.40 per million output tokens). This is a comparison estimate, not the account invoice: Cloudflare's platform pricing bills Workers AI usage in neurons, with a 10,000-neuron daily free allocation and paid usage priced at $0.011 per 1,000 neurons. [Model capabilities and token rates](https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/) · [Platform neuron billing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

## Scoring and decision

Report raw measurements, not just a single composite score:

1. Acceptance tests passed / total (primary correctness measure).
2. Scope discipline: only `src/text_metrics.py` should change.
3. Patch review: correctness, maintainability, and unnecessary changes.
4. Wall-clock time, model input/output tokens, neurons, retries, and tool failures.
5. Reproducibility across three independent runs.
6. Isolation probe, timeout, and cleanup results.

Do not declare a winner from a single successful run. A candidate is not considered acceptable if its isolation probe fails, it produces unsafe output, or it requires access outside the approved model broker.

This first pass is deliberately a narrow, single-task baseline. Even three repetitions do not establish a general winner across all software work; add at least two more task families (for example, bug diagnosis and multi-file feature work) before making a final architecture choice.

## Run-state labels

- `PREPARED`: synthetic fixture and evaluation protocol exist.
- `GATEWAY_IMPLEMENTED`: credential gateway source, offline tests, and Wrangler dry-run pass.
- `GATEWAY_LIVE`: deployed Worker and OIDC-protected live model smoke test pass.
- `ISOLATION_PREPARED`: disposable-VM/container harness and adversarial preflight are implemented.
- `ISOLATION_VALIDATED`: the adversarial preflight passes on the actual GitHub runner image.
- `LIVE_BENCHMARKED`: both candidates complete all three runs under the frozen protocol.
- `DECISION_REVIEW`: results are reviewed; no automatic runtime selection.

Current state: **GATEWAY_LIVE + ISOLATION_PREPARED**. The next manual run of `.github/workflows/runtime-benchmark.yml` must validate isolation and produce the six candidate results. No agent has been run yet.
