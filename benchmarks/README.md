# OpenHands vs OpenCode benchmark foundation

**Status: fixture and evaluation protocol prepared; no coding agent has been run.**

This benchmark uses only a synthetic Python package. It does not clone, mount, or access any real project repository. The benchmark is intentionally separate from the production control plane.

## Frozen task

Both candidates receive the exact same starter snapshot in independent, fresh workspaces:

- Task: implement the text metrics API described in `tasks/text-metrics.md`.
- Fixture: `fixtures/text-metrics/`.
- Independent acceptance tests: `evaluator/test_text_metrics.py`.
- Model target: Cloudflare Workers AI `@cf/zai-org/glm-4.7-flash`.
- Provider endpoint: Cloudflare's OpenAI-compatible Chat Completions endpoint.
- Candidate versions: OpenHands SDK `1.73.1`; OpenCode CLI and SDK `2.6.4`.

The task, fixture commit, prompt, model identifier, timeout, token/cost ceiling, and acceptance-test commit must be identical for both runs. Use separate disposable workspaces and run order should be alternated across repetitions to reduce order effects.

## Scoring

Report raw measurements, not just a single composite score:

1. Acceptance tests passed / total (primary correctness measure).
2. Public regression tests passed / total.
3. Patch review: correctness, maintainability, scope discipline, and unnecessary changes.
4. Wall-clock time, model input/output tokens, estimated cost, retries, and tool failures.
5. Reproducibility across at least three runs per candidate.
6. Cancellation, timeout, cleanup, and security-control results.

Do not declare a winner from one run. If either candidate fails to expose reliable token/cost accounting, mark that metric unavailable rather than estimating it from unrelated usage.

## Mandatory isolation architecture

**Do not run the agent benchmark in the FastAPI control-plane process or on a developer workstation.** Do not use a normal GitHub Actions job as the final execution sandbox.

The intended arrangement is:

- One fresh VM per candidate run. GitHub-hosted standard runners such as `ubuntu-latest` provision a new VM per job and decommission it afterward, so they are a practical low-cost first host for this synthetic benchmark. Use separate jobs for the two candidates. Do not use `ubuntu-slim`: it runs in a container on a shared VM, not a dedicated VM.
- For any longer-lived or production-adjacent use, move to a dedicated VM or microVM per run.
- Non-root agent user; read-only root filesystem; only the synthetic workspace writable.
- No Docker socket, host home directory, cloud metadata endpoint, GitHub credentials, repository write token, or control-plane environment mounted into the agent VM.
- Default-deny network. Agent egress only to a narrow model-gateway endpoint; no arbitrary internet or GitHub access.
- The Cloudflare token exists only in a separately isolated gateway service. The agent sees a short-lived gateway credential, never the Cloudflare token.
- Gateway allowlists the exact Cloudflare chat-completions route and model, applies request/response size limits, and enforces per-run token/cost/time budgets.
- VM resource limits, process limits, wall-clock timeout, output-size limits, and guaranteed destruction after each run.
- The evaluator runs outside the agent VM, mounts acceptance tests read-only, and collects only the final patch and sanitized metrics.
- Verify that the agent cannot reach the gateway host filesystem, metadata services, control plane, or another candidate's workspace.

A Docker container alone is not accepted as proof of a strong isolation boundary. Docker may be used inside a disposable VM as a secondary boundary, not as a substitute for the VM boundary.

## Why the live run is gated

A credential gateway implementation now exists in `gateway/` and has passed offline cryptographic/budget tests plus a Wrangler bundle dry-run. It is not deployed yet. The Cloudflare Workers AI token remains read-only and is held only as a Worker secret after deployment; the candidate agents receive only short-lived, run-scoped HMAC tokens issued to the exact GitHub OIDC identity of the manual benchmark workflow.

The live coding benchmark is still blocked. Before any candidate runs, the Worker must be deployed, the OIDC-protected gateway smoke test must pass, and the disposable-VM/container egress isolation must be implemented and adversarially verified. No agent has been run and no live model request has been made by the benchmark so far.

## Run-state labels

- `PREPARED`: fixture and protocol exist.
- `GATEWAY_IMPLEMENTED`: credential gateway source, offline tests, and Wrangler dry-run pass; Worker is not necessarily deployed.
- `ISOLATION_VALIDATED`: adversarial isolation checks pass on the actual VM image.
- `LIVE_BENCHMARKED`: both candidates complete the same task under the frozen protocol.
- `DECISION_REVIEW`: results are reviewed; no automatic runtime selection.

Current state: **GATEWAY_IMPLEMENTED**. Worker deployment, gateway smoke, and agent isolation are still pending.
