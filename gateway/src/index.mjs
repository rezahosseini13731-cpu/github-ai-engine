const MODEL = "@cf/zai-org/glm-4.7-flash";
const CHAT_PATH = "/v1/chat/completions";
const MAX_BODY_BYTES = 64 * 1024;
const MAX_TOTAL_INPUT_BYTES = 2 * 1024 * 1024;
const MAX_COMPLETION_TOKENS = 2048;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function b64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function fromB64url(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = atob(normalized + "=".repeat((4 - normalized.length % 4) % 4));
  return Uint8Array.from(binary, (char) => char.charCodeAt(0));
}

export async function sign(payload, secret) {
  const key = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
  );
  const body = b64url(new TextEncoder().encode(JSON.stringify(payload)));
  const signature = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(body)));
  return body + "." + b64url(signature);
}

export async function verify(token, secret) {
  try {
    if (typeof token !== "string" || token.length > 4096) return null;
    const parts = token.split(".");
    if (parts.length !== 2) return null;
    const payloadBytes = fromB64url(parts[0]);
    const claims = JSON.parse(new TextDecoder().decode(payloadBytes));
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"],
    );
    const valid = await crypto.subtle.verify("HMAC", key, fromB64url(parts[1]), new TextEncoder().encode(parts[0]));
    if (!valid || !claims || claims.iss !== "hosseini-runtime-gateway" || claims.aud !== "chat-completions") return null;
    const now = Math.floor(Date.now() / 1000);
    if (!Number.isInteger(claims.iat) || !Number.isInteger(claims.exp) || claims.iat > now + 30 || claims.exp <= now || claims.exp - claims.iat > 3600) return null;
    if (typeof claims.run_id !== "string" || !/^[a-zA-Z0-9_-]{1,80}$/.test(claims.run_id)) return null;
    if (!Number.isInteger(claims.max_requests) || claims.max_requests < 1 || claims.max_requests > 30) return null;
    if (!Number.isInteger(claims.max_output_tokens) || claims.max_output_tokens < 1 || claims.max_output_tokens > 12000) return null;
    return claims;
  } catch {
    return null;
  }
}

export async function verifyGitHubOidc(token) {
  try {
    if (typeof token !== "string" || token.length > 8192) return null;
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const header = JSON.parse(new TextDecoder().decode(fromB64url(parts[0])));
    const claims = JSON.parse(new TextDecoder().decode(fromB64url(parts[1])));
    if (header.alg !== "RS256" || typeof header.kid !== "string") return null;
    const jwksResponse = await fetch("https://token.actions.githubusercontent.com/.well-known/jwks");
    if (!jwksResponse.ok) return null;
    const jwks = await jwksResponse.json();
    const jwk = jwks.keys?.find((key) => key.kid === header.kid && key.kty === "RSA");
    if (!jwk) return null;
    const key = await crypto.subtle.importKey(
      "jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"],
    );
    const valid = await crypto.subtle.verify(
      "RSASSA-PKCS1-v1_5", key, fromB64url(parts[2]), new TextEncoder().encode(parts[0] + "." + parts[1]),
    );
    if (!valid || claims.iss !== "https://token.actions.githubusercontent.com") return null;
    const now = Math.floor(Date.now() / 1000);
    const audiences = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
    if (!audiences.includes("hosseini-runtime-gateway") || !Number.isInteger(claims.iat) || !Number.isInteger(claims.exp) || claims.iat > now + 30 || claims.exp <= now || claims.exp - now > 600) return null;
    if (claims.nbf !== undefined && (!Number.isInteger(claims.nbf) || claims.nbf > now + 30)) return null;
    if (claims.repository !== "rezahosseini13731-cpu/github-ai-engine") return null;
    if (claims.ref !== "refs/heads/develop" || claims.sub !== "repo:rezahosseini13731-cpu@364426163/github-ai-engine@1504894487:ref:refs/heads/develop" || claims.event_name !== "workflow_dispatch") return null;
    if (claims.workflow_ref !== "rezahosseini13731-cpu/github-ai-engine/.github/workflows/runtime-benchmark.yml@refs/heads/develop") return null;
    if (!/^\d+$/.test(String(claims.run_id)) || !/^\d+$/.test(String(claims.run_attempt))) return null;
    return claims;
  } catch {
    return null;
  }
}

export function validateIssueRequest(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return "JSON object required";
  if (typeof value.run_id !== "string" || !/^[a-zA-Z0-9_-]{1,80}$/.test(value.run_id)) return "invalid run_id";
  const ttl = value.expires_in_seconds ?? 900;
  const requests = value.max_requests ?? 12;
  const tokens = value.max_output_tokens ?? 4096;
  if (!Number.isInteger(ttl) || ttl < 60 || ttl > 3600) return "expires_in_seconds must be 60..3600";
  if (!Number.isInteger(requests) || requests < 1 || requests > 30) return "max_requests must be 1..30";
  if (!Number.isInteger(tokens) || tokens < 1 || tokens > 12000) return "max_output_tokens must be 1..12000";
  return { run_id: value.run_id, ttl, requests, tokens };
}

export class RunBudget {
  constructor(state) { this.state = state; }

  async fetch(request) {
    if (request.method !== "POST" || new URL(request.url).pathname !== "/consume") return new Response("not found", { status: 404 });
    const input = await request.json();
    const { run_id, request_id, output_tokens, input_bytes, max_requests, max_output_tokens, max_input_bytes, exp } = input;
    if (!run_id || !request_id || !Number.isInteger(output_tokens) || output_tokens < 1 || !Number.isInteger(input_bytes) || input_bytes < 1) return new Response("bad request", { status: 400 });
    if (exp <= Math.floor(Date.now() / 1000)) return new Response("expired", { status: 401 });

    const result = await this.state.storage.transaction(async (txn) => {
      const key = "run";
      const current = await txn.get(key);
      const record = current ?? { run_id, requests: 0, reserved_tokens: 0, input_bytes: 0, exp, max_requests, max_output_tokens, max_input_bytes };
      if (record.run_id !== run_id || record.exp !== exp || record.max_requests !== max_requests || record.max_output_tokens !== max_output_tokens || record.max_input_bytes !== max_input_bytes) return { ok: false, reason: "run_scope_mismatch" };
      if (record.requests + 1 > max_requests) return { ok: false, reason: "request_budget_exhausted" };
      if (record.reserved_tokens + output_tokens > max_output_tokens) return { ok: false, reason: "token_budget_exhausted" };
      if (record.input_bytes + input_bytes > max_input_bytes) return { ok: false, reason: "input_budget_exhausted" };
      record.requests += 1;
      record.reserved_tokens += output_tokens;
      record.input_bytes += input_bytes;
      await txn.put(key, record);
      return { ok: true, requests: record.requests, reserved_tokens: record.reserved_tokens };
    });
    return json(result, result.ok ? 200 : 429);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/admin/issue") {
      if (!env.SIGNING_SECRET) return json({ error: "issuer_not_configured" }, 503);
      const authorization = request.headers.get("authorization") || "";
      const oidc = await verifyGitHubOidc(authorization.startsWith("Bearer ") ? authorization.slice(7) : "");
      if (!oidc) return json({ error: "untrusted_github_workflow_identity" }, 401);
      let body;
      try { body = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
      const valid = validateIssueRequest(body);
      if (typeof valid === "string") return json({ error: valid }, 400);
      const expectedRunPrefix = `${oidc.run_id}-${oidc.run_attempt}-`;
      if (!valid.run_id.startsWith(expectedRunPrefix) || !["openhands", "opencode"].includes(valid.run_id.slice(expectedRunPrefix.length))) {
        return json({ error: "run_id_not_bound_to_workflow_run" }, 403);
      }
      const now = Math.floor(Date.now() / 1000);
      const claims = {
        iss: "hosseini-runtime-gateway",
        aud: "chat-completions",
        run_id: valid.run_id,
        iat: now,
        exp: now + valid.ttl,
        max_requests: valid.requests,
        max_output_tokens: valid.tokens,
      };
      return json({ access_token: await sign(claims, env.SIGNING_SECRET), token_type: "Bearer", expires_at: claims.exp });
    }

    if (request.method !== "POST" || url.pathname !== CHAT_PATH) return json({ error: "not_found" }, 404);
    if (!env.SIGNING_SECRET || !env.RUN_BUDGETS || !env.CLOUDFLARE_ACCOUNT_ID || !env.CLOUDFLARE_API_TOKEN) {
      return json({ error: "gateway_not_configured" }, 503);
    }

    const authorization = request.headers.get("authorization") || "";
    const claims = await verify(authorization.startsWith("Bearer ") ? authorization.slice(7) : "", env.SIGNING_SECRET);
    if (!claims) return json({ error: "invalid_or_expired_run_token" }, 401);

    const length = Number(request.headers.get("content-length") || 0);
    if (length > MAX_BODY_BYTES) return json({ error: "request_too_large" }, 413);
    const raw = await request.text();
    const rawBytes = new TextEncoder().encode(raw);
    if (rawBytes.byteLength > MAX_BODY_BYTES) return json({ error: "request_too_large" }, 413);

    let body;
    try { body = JSON.parse(raw); } catch { return json({ error: "invalid_json" }, 400); }
    if (!body || typeof body !== "object" || body.model !== MODEL || !Array.isArray(body.messages)) {
      return json({ error: "only_allowlisted_model_and_chat_messages_supported" }, 400);
    }
    const requested = body.max_tokens ?? body.max_completion_tokens;
    if (!Number.isInteger(requested) || requested < 1 || requested > MAX_COMPLETION_TOKENS) {
      return json({ error: `max_tokens must be 1..${MAX_COMPLETION_TOKENS}` }, 400);
    }
    body.max_tokens = requested;
    if (body.stream === true) {
      body.stream_options = { ...(body.stream_options || {}), include_usage: true };
    }
    delete body.max_completion_tokens;
    body.model = MODEL;

    const budgetId = env.RUN_BUDGETS.idFromName(claims.run_id);
    const budgetStub = env.RUN_BUDGETS.get(budgetId);
    const budgetResponse = await budgetStub.fetch("https://budget.internal/consume", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        run_id: claims.run_id,
        request_id: crypto.randomUUID(),
        output_tokens: requested,
        input_bytes: rawBytes.byteLength,
        max_requests: claims.max_requests,
        max_output_tokens: claims.max_output_tokens,
        max_input_bytes: MAX_TOTAL_INPUT_BYTES,
        exp: claims.exp,
      }),
    });
    if (!budgetResponse.ok) {
      const details = await budgetResponse.json();
      // Cumulative input exhaustion is deterministic for this run, not transient.
      // HTTP 413 prevents SDKs from retrying a request that cannot fit the run budget.
      const status = details?.reason === "input_budget_exhausted" ? 413 : 429;
      return json({ error: "run_budget_exhausted", details }, status);
    }

    const endpoint = `https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions`;
    let upstream;
    try {
      upstream = await fetch(endpoint, {
        method: "POST",
        headers: {
          authorization: `Bearer ${env.CLOUDFLARE_API_TOKEN}`,
          "content-type": "application/json",
        },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(60000),
      });
    } catch {
      return json({ error: "upstream_unavailable_or_timed_out" }, 502);
    }
    const declaredLength = Number(upstream.headers.get("content-length") || 0);
    if (declaredLength > 1024 * 1024) return json({ error: "upstream_response_too_large" }, 502);
    if (!upstream.body) return new Response(null, { status: upstream.status, headers: { "cache-control": "no-store" } });
    let total = 0;
    const boundedBody = upstream.body.pipeThrough(new TransformStream({
      transform(chunk, controller) {
        total += chunk.byteLength;
        if (total > 1024 * 1024) {
          controller.error(new Error("upstream_response_too_large"));
          return;
        }
        controller.enqueue(chunk);
      },
    }));
    return new Response(boundedBody, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
      },
    });
  },
};
