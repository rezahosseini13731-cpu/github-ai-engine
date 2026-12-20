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

## Not yet implemented

Authentication, authorization, secret management, audit storage, sandboxing, and GitHub App integration are not implemented in the initial scaffold. Do not deploy this scaffold or connect it to a real repository as an operational agent.
