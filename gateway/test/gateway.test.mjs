import test from "node:test";
import assert from "node:assert/strict";
import { RunBudget, sign, verify, validateIssueRequest } from "../src/index.mjs";

test("accepts bounded run-token policy", () => {
  assert.deepEqual(validateIssueRequest({ run_id: "openhands-01" }), {
    run_id: "openhands-01", ttl: 900, requests: 12, tokens: 4096,
  });
});

test("rejects malformed run ids", () => {
  assert.equal(validateIssueRequest({ run_id: "../other-run" }), "invalid run_id");
});

test("rejects excessive token lifetime", () => {
  assert.match(validateIssueRequest({ run_id: "run1", expires_in_seconds: 3601 }), /60\.\.3600/);
});

test("rejects unbounded request counts", () => {
  assert.match(validateIssueRequest({ run_id: "run1", max_requests: 1000 }), /1\.\.30/);
});

test("rejects unbounded output budget", () => {
  assert.match(validateIssueRequest({ run_id: "run1", max_output_tokens: 999999 }), /1\.\.12000/);
});

test("rejects non-object input", () => {
  assert.equal(validateIssueRequest([]), "JSON object required");
});


test("signed run token validates and is scoped", async () => {
  const now = Math.floor(Date.now() / 1000);
  const claims = {
    iss: "hosseini-runtime-gateway",
    aud: "chat-completions",
    run_id: "openhands-01",
    iat: now,
    exp: now + 300,
    max_requests: 5,
    max_output_tokens: 1500,
  };
  const token = await sign(claims, "test-signing-secret-with-enough-entropy");
  assert.deepEqual(await verify(token, "test-signing-secret-with-enough-entropy"), claims);
  assert.equal(await verify(token, "wrong-secret"), null);
});

test("rejects expired, overlong, or wrong-audience tokens", async () => {
  const now = Math.floor(Date.now() / 1000);
  const secret = "test-signing-secret-with-enough-entropy";
  for (const claims of [
    { iss: "hosseini-runtime-gateway", aud: "chat-completions", run_id: "r1", iat: now - 100, exp: now - 1, max_requests: 1, max_output_tokens: 1 },
    { iss: "hosseini-runtime-gateway", aud: "chat-completions", run_id: "r1", iat: now, exp: now + 3601, max_requests: 1, max_output_tokens: 1 },
    { iss: "hosseini-runtime-gateway", aud: "other", run_id: "r1", iat: now, exp: now + 60, max_requests: 1, max_output_tokens: 1 },
  ]) {
    assert.equal(await verify(await sign(claims, secret), secret), null);
  }
});

test("rejects malformed token without throwing", async () => {
  assert.equal(await verify("not-a-token", "secret"), null);
  assert.equal(await verify("%%%..%%%", "secret"), null);
});


test("durable budget cannot be expanded by a second token for the same run", async () => {
  const records = new Map();
  const state = {
    storage: {
      transaction: async (fn) => fn({
        get: async (key) => records.get(key),
        put: async (key, value) => records.set(key, structuredClone(value)),
      }),
    },
  };
  const budget = new RunBudget(state);
  const consume = (limits) => budget.fetch(new Request("https://budget.internal/consume", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      run_id: "openhands-01", request_id: crypto.randomUUID(), output_tokens: 10, input_bytes: 10, max_input_bytes: 256,
      exp: 9999999999, ...limits,
    }),
  }));
  const first = await consume({ max_requests: 1, max_output_tokens: 10 });
  assert.equal(first.status, 200);
  const expanded = await consume({ max_requests: 30, max_output_tokens: 12000 });
  assert.equal(expanded.status, 429);
  assert.deepEqual(await expanded.json(), { ok: false, reason: "run_scope_mismatch" });
});


test("durable budget enforces cumulative input bytes", async () => {
  const records = new Map();
  const state = {
    storage: {
      transaction: async (fn) => fn({
        get: async (key) => records.get(key),
        put: async (key, value) => records.set(key, structuredClone(value)),
      }),
    },
  };
  const budget = new RunBudget(state);
  const consume = (inputBytes) => budget.fetch(new Request("https://budget.internal/consume", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      run_id: "opencode-01", request_id: crypto.randomUUID(), output_tokens: 1,
      input_bytes: inputBytes, max_input_bytes: 100, max_requests: 5,
      max_output_tokens: 100, exp: 9999999999,
    }),
  }));
  assert.equal((await consume(60)).status, 200);
  const over = await consume(50);
  assert.equal(over.status, 429);
  assert.deepEqual(await over.json(), { ok: false, reason: "input_budget_exhausted" });
});
