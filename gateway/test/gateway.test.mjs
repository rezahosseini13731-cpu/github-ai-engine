import test from "node:test";
import assert from "node:assert/strict";
import { validateIssueRequest } from "../src/index.mjs";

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
