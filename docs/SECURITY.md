# Security baseline

- Never commit API tokens, GitHub App private keys, installation tokens, or customer data.
- Load secrets from a secret manager or environment injection; do not log them.
- Do not expose unauthenticated task, repository, or execution endpoints.
- Do not execute generated shell commands or code on the API/control-plane host.
- Treat repository contents, issues, pull-request text, and model output as untrusted.
- Use an explicit per-project allowlist and least-privilege GitHub App permissions.
- Require human approval for writes, external side effects, merges, releases, and deployments.
- Record actor, project, requested action, policy decision, approval, and outcome in tamper-resistant audit storage.
- Apply network egress restrictions, CPU/memory/time limits, filesystem isolation, and cleanup to job runners.
- Redact credentials and sensitive payloads from errors and logs.

## Benchmark-only isolation

The OpenHands/OpenCode comparison uses a separate, synthetic-only harness:
- Each candidate runs in a disposable GitHub-hosted VM and a non-root, read-only-rootfs container.
- The candidate container has no network interface beyond a loopback-only namespace shared with a proxy sidecar. The sidecar has no network route and mounts only a Unix socket to a narrowly scoped runner-side model broker.
- The candidate's writable project workspace contains only the synthetic fixture and task; its image also contains the pinned agent/runtime dependencies and non-secret probe/configuration files. It receives no GitHub token, OIDC token, Cloudflare credential, gateway run token, Docker socket, host home directory, or evaluator test file.
- The runner-side broker exposes only one model route and one model ID, enforces request/response bounds and a per-run budget, and forwards to the fixed credential gateway.
- The evaluator runs separately with no network, no credentials, a read-only root filesystem, and a read-only mount of the candidate source. Untrusted candidate code is never imported or executed by the runner host.
- An adversarial probe must pass before any candidate is launched.

These controls are limited to the benchmark harness. They do not mean the FastAPI control plane is ready to run arbitrary agents.

## Not yet implemented in the production control plane

Authentication, authorization, audit persistence, GitHub App integration, task orchestration, approval enforcement, and production sandbox lifecycle management remain unimplemented in the initial scaffold. Do not deploy this scaffold or connect it to a real repository as an operational agent.
