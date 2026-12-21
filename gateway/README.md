# Runtime credential gateway

This Worker is a credential boundary for the synthetic OpenHands/OpenCode benchmark. It is not a general-purpose proxy.

## Security properties

- Only `POST /v1/chat/completions` and the separately authenticated `POST /admin/issue` endpoint are exposed.
- Chat requests are pinned to `@cf/zai-org/glm-4.7-flash`; streaming is rejected until usage accounting is implemented and tested.
- The Worker holds the Cloudflare Workers AI API token as a Worker secret. It is never returned to a caller or forwarded to an agent.
- The issuer secret and HMAC signing secret are separate Worker secrets. The issuer secret must stay in the trusted control plane.
- Issued run tokens are HMAC-signed, short-lived, audience-bound, and scoped to one run ID.
- A Durable Object atomically enforces per-run request and conservative output-token reservation budgets across concurrent calls.
- Per-request body (64 KiB), cumulative per-run input (256 KiB), output-token per-call, total reserved output-token, and request-count limits are enforced.
- No CORS policy is enabled. The gateway does not offer arbitrary URL forwarding or model selection.

The token budget reserves the requested maximum output tokens for each call; it intentionally does not refund unused tokens. This is conservative and prevents parallel requests from overspending the configured ceiling.

## Required Worker secrets

Set these with Wrangler secrets, never commit them:

- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_API_TOKEN` — Workers AI Read only
- `ISSUER_SECRET` — high-entropy secret held only by the trusted issuer
- `SIGNING_SECRET` — independent high-entropy HMAC key

The deploy identity needs permission to deploy Workers and manage the Durable Object binding. The runtime AI token itself does not need Worker deployment permissions.

## Offline checks

From this directory:

```sh
node --test
```

## Deployment status

**Not deployed.** The current repository token for Workers AI is read-only and cannot deploy this Worker. Before deployment, configure a separate least-privilege Cloudflare deployment token in the trusted GitHub environment, then deploy only after reviewing the Worker and running the isolation checks. Never expose the deployment token, issuer secret, signing secret, or AI token to either candidate process.

## Remaining release gates

1. Deploy the Worker and set its secrets.
2. Restrict the issuer endpoint at the network/control-plane layer; do not give its secret to benchmark agents.
3. Validate authentication, expiry, wrong audience, model allowlist, oversized bodies, concurrent budget exhaustion, and upstream error handling.
4. Verify agent egress is limited to the gateway from disposable VMs, and that the agent cannot access metadata, GitHub credentials, host mounts, or the other candidate's workspace.
5. Verify OpenHands and OpenCode tool-call compatibility against the gateway. Streaming is currently disabled by design.
6. Run at least three independent repetitions per candidate and retain raw sanitized metrics.

A successful unit test or Worker deployment is not proof of VM isolation. Do not label the benchmark `ISOLATION_VALIDATED` until adversarial checks pass on the actual runner image.
