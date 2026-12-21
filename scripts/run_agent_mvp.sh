#!/usr/bin/env bash
set -euo pipefail

: "${RUNTIME_GATEWAY_ORIGIN:?RUNTIME_GATEWAY_ORIGIN is required}"
: "${ACTIONS_ID_TOKEN_REQUEST_URL:?GitHub OIDC request URL missing}"
: "${ACTIONS_ID_TOKEN_REQUEST_TOKEN:?GitHub OIDC request token missing}"
: "${GITHUB_RUN_ID:?GitHub run ID missing}"
: "${GITHUB_RUN_ATTEMPT:?GitHub run attempt missing}"
: "${RUNNER_TEMP:?RUNNER_TEMP missing}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE missing}"

RUN_ID="${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-opencode"
ORIGIN="${RUNTIME_GATEWAY_ORIGIN%/}"
SOCKET_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ghai-mvp-socket.XXXXXX")"
SOCKET="${SOCKET_DIR}/gateway.sock"
METRICS="${RUNNER_TEMP}/gateway-mvp.jsonl"
BROKER_LOG="${RUNNER_TEMP}/gateway-mvp.log"
STARTER="${RUNNER_TEMP}/mvp-starter"
OUTPUT="${RUNNER_TEMP}/mvp-output"
SAFE_SOURCE="${RUNNER_TEMP}/mvp-safe.py"
INSPECT_JSON="${RUNNER_TEMP}/mvp-inspect.json"
ARTIFACT_DIR="${GITHUB_WORKSPACE}/benchmark-artifacts/mvp"
mkdir -p "$STARTER" "$ARTIFACT_DIR" "$OUTPUT" "$SOCKET_DIR"
chmod 755 "$SOCKET_DIR"
cp -a benchmarks/fixtures/text-metrics/. "$STARTER/"
chmod -R a+rwX "$STARTER"
: > "$METRICS"

BROKER_PID=""
PROXY_NAME="benchmark-proxy-mvp-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
AGENT_NAME="benchmark-agent-mvp-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
cleanup() {
  docker rm -f "$AGENT_NAME" "$PROXY_NAME" >/dev/null 2>&1 || true
  if [[ -n "$BROKER_PID" ]]; then
    kill "$BROKER_PID" >/dev/null 2>&1 || true
    wait "$BROKER_PID" >/dev/null 2>&1 || true
  fi
  rm -f "$SOCKET"
  rm -rf "$SOCKET_DIR"
}
trap cleanup EXIT

echo "Requesting short-lived GitHub OIDC identity for the single-task MVP."
OIDC_ERROR="${RUNNER_TEMP}/oidc-mvp.stderr"
OIDC_RESPONSE="$(curl --connect-timeout 10 --max-time 30 -fsS \
  -H "Authorization: bearer ${ACTIONS_ID_TOKEN_REQUEST_TOKEN}" \
  "${ACTIONS_ID_TOKEN_REQUEST_URL}&audience=hosseini-runtime-gateway" 2>"$OIDC_ERROR")" || {
    echo "GitHub OIDC token request failed."
    sed -n '1,3p' "$OIDC_ERROR" || true
    exit 1
  }
OIDC_TOKEN="$(jq -er '.value' <<< "$OIDC_RESPONSE")"
echo "::add-mask::${OIDC_TOKEN}"
ISSUE_BODY="$(jq -nc --arg id "$RUN_ID" '{run_id:$id,expires_in_seconds:1800,max_requests:8,max_output_tokens:4096}')"
ISSUE_FILE="${RUNNER_TEMP}/gateway-mvp-issue.json"
ISSUE_STATUS="$(curl --connect-timeout 10 --max-time 30 -sS -o "$ISSUE_FILE" -w '%{http_code}' \
  -X POST "${ORIGIN}/admin/issue" -H "Authorization: Bearer ${OIDC_TOKEN}" \
  -H "Content-Type: application/json" --data-binary "$ISSUE_BODY")"
unset OIDC_RESPONSE OIDC_TOKEN ACTIONS_ID_TOKEN_REQUEST_TOKEN ACTIONS_ID_TOKEN_REQUEST_URL
rm -f "$OIDC_ERROR"
if [[ "$ISSUE_STATUS" != "200" ]]; then
  echo "Gateway rejected benchmark identity (HTTP ${ISSUE_STATUS})."
  jq -c '{error}' "$ISSUE_FILE" 2>/dev/null || true
  exit 1
fi
RUN_TOKEN="$(jq -er '.access_token' "$ISSUE_FILE")"
rm -f "$ISSUE_FILE"
echo "::add-mask::${RUN_TOKEN}"
env -i PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  RUNTIME_GATEWAY_ORIGIN="$ORIGIN" RUN_TOKEN="$RUN_TOKEN" METRICS_PATH="$METRICS" \
  python3 benchmarks/runtime/gateway_broker.py --socket "$SOCKET" >"$BROKER_LOG" 2>&1 &
BROKER_PID=$!
unset RUN_TOKEN
for _ in $(seq 1 50); do [[ -S "$SOCKET" ]] && break; sleep 0.1; done
[[ -S "$SOCKET" ]] || { sed -n '1,20p' "$BROKER_LOG"; exit 1; }

bash scripts/start_isolated_proxy.sh ghai-opencode:mvp "$PROXY_NAME" "$SOCKET_DIR"
docker create --name "$AGENT_NAME" --network "container:$PROXY_NAME" \
  --user 10001:10001 --read-only --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 128 --memory 2g --cpus 2 --ulimit nofile=1024:1024 \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,uid=10001,gid=10001 \
  --tmpfs /home/agent:rw,nosuid,nodev,size=64m,uid=10001,gid=10001 \
  --tmpfs /workspace:rw,nosuid,nodev,size=64m,uid=10001,gid=10001 \
  --tmpfs /run:rw,nosuid,nodev,size=16m,uid=10001,gid=10001 \
  --env HOME=/home/agent --workdir /workspace --entrypoint sleep ghai-opencode:mvp infinity >/dev/null
docker start "$AGENT_NAME" >/dev/null
tar -C "$STARTER" -cf - . | docker exec -i --user 10001:10001 "$AGENT_NAME" python3 /opt/benchmark/seed_workspace.py
docker exec --user 10001:10001 "$AGENT_NAME" sh -lc 'git init -q -b benchmark && git config user.name "Synthetic Benchmark" && git config user.email "benchmark@example.invalid" && git add . && GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z" git commit -m "Initial synthetic fixture" -q'
for _ in $(seq 1 30); do
  if docker exec --user 10001:10001 "$AGENT_NAME" python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1).read()' >/dev/null 2>&1; then break; fi
  sleep 0.1
done
docker exec --user 10001:10001 "$AGENT_NAME" python3 /opt/benchmark/isolation_probe.py
echo "Running the bounded single-task coding agent."
docker exec --user 10001:10001 "$AGENT_NAME" python3 /opt/benchmark/agent_mvp.py /opt/benchmark/task.md
docker stop --time 5 "$AGENT_NAME" >/dev/null
docker cp "$AGENT_NAME:/workspace/." "$OUTPUT/" >/dev/null
sudo chown -hR "$(id -u):$(id -g)" "$OUTPUT"
sudo chmod -R u+rwX "$OUTPUT" || true
python3 scripts/inspect_benchmark_candidate.py --starter "$STARTER" --workspace "$OUTPUT" --safe-source "$SAFE_SOURCE" > "$INSPECT_JSON"
cat "$INSPECT_JSON"
jq -e '.safe == true and .scope_ok == true and .changed_files == ["src/text_metrics.py"]' "$INSPECT_JSON" >/dev/null
EVAL_JSON="$(timeout --signal=TERM --kill-after=5s 60s docker run --rm --network none --user 10001:10001 --read-only \
  --cap-drop ALL --security-opt no-new-privileges --pids-limit 64 --memory 512m --cpus 1 \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m,uid=10001,gid=10001 \
  --mount "type=bind,src=${SAFE_SOURCE},dst=/candidate/text_metrics.py,readonly" \
  ghai-evaluator:mvp 2>&1)"
echo "$EVAL_JSON" | tee "$ARTIFACT_DIR/evaluation.json"
jq -e '.success == true and .passed == 6 and .failed == 0 and .skipped == 0' <<< "$EVAL_JSON" >/dev/null
cp "$SAFE_SOURCE" "$ARTIFACT_DIR/text_metrics.py"
cp "$INSPECT_JSON" "$ARTIFACT_DIR/inspection.json"
cp "$METRICS" "$ARTIFACT_DIR/model-usage.jsonl"
echo '{"status":"PASS","candidate":"single-task-agent-mvp","repetitions":1}' > "$ARTIFACT_DIR/summary.json"
echo "AGENT_MVP_ACCEPTANCE_PASS"
