#!/usr/bin/env bash
set -euo pipefail

CANDIDATE="${1:?candidate required: openhands or opencode}"
IMAGE="${2:?candidate image required}"
EVALUATOR_IMAGE="${3:?evaluator image required}"
case "$CANDIDATE" in openhands|opencode) ;; *) echo "Unsupported candidate"; exit 2 ;; esac

: "${RUNTIME_GATEWAY_ORIGIN:?RUNTIME_GATEWAY_ORIGIN is required}"
: "${ACTIONS_ID_TOKEN_REQUEST_URL:?GitHub OIDC request URL missing}"
: "${ACTIONS_ID_TOKEN_REQUEST_TOKEN:?GitHub OIDC request token missing}"
: "${GITHUB_RUN_ID:?GitHub run ID missing}"
: "${GITHUB_RUN_ATTEMPT:?GitHub run attempt missing}"
: "${RUNNER_TEMP:?RUNNER_TEMP missing}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE missing}"

RUN_ID="${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-${CANDIDATE}"
ORIGIN="${RUNTIME_GATEWAY_ORIGIN%/}"
SOCKET_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ghai-benchmark-socket.XXXXXX")"
SOCKET="${SOCKET_DIR}/gateway.sock"
METRICS="${RUNNER_TEMP}/gateway-${RUN_ID}.jsonl"
RESULTS="${RUNNER_TEMP}/${CANDIDATE}-results.jsonl"
BROKER_LOG="${RUNNER_TEMP}/gateway-${RUN_ID}.log"
STARTER="${RUNNER_TEMP}/${CANDIDATE}-starter"
ARTIFACT_DIR="${GITHUB_WORKSPACE}/benchmark-artifacts/${CANDIDATE}"
mkdir -p "$STARTER" "$ARTIFACT_DIR" "$SOCKET_DIR"
chmod 755 "$SOCKET_DIR"
cp -a benchmarks/fixtures/text-metrics/. "$STARTER/"
chmod -R a+rwX "$STARTER"
: > "$METRICS"
: > "$RESULTS"

BROKER_PID=""
cleanup() {
  docker ps -aq --filter "name=^benchmark-proxy-${RUN_ID}-" | xargs -r docker rm -f >/dev/null 2>&1 || true
  docker ps -aq --filter "name=^benchmark-agent-${RUN_ID}-" | xargs -r docker rm -f >/dev/null 2>&1 || true
  if [[ -n "$BROKER_PID" ]]; then
    kill "$BROKER_PID" >/dev/null 2>&1 || true
    wait "$BROKER_PID" >/dev/null 2>&1 || true
  fi
  rm -f "$SOCKET"
  rm -rf "$SOCKET_DIR"
}
trap cleanup EXIT

echo "Requesting short-lived GitHub OIDC identity for ${CANDIDATE} benchmark."
OIDC_ERROR="${RUNNER_TEMP}/oidc-${CANDIDATE}.stderr"
OIDC_CURL_EXIT=0
if OIDC_RESPONSE="$(curl --connect-timeout 10 --max-time 30 -fsS \
  -H "Authorization: bearer ${ACTIONS_ID_TOKEN_REQUEST_TOKEN}" \
  "${ACTIONS_ID_TOKEN_REQUEST_URL}&audience=hosseini-runtime-gateway" 2>"$OIDC_ERROR")"; then
  OIDC_CURL_EXIT=0
else
  OIDC_CURL_EXIT=$?
fi
if [[ "$OIDC_CURL_EXIT" -ne 0 ]]; then
  echo "GitHub OIDC token request failed (curl exit ${OIDC_CURL_EXIT})."
  sed -n '1,3p' "$OIDC_ERROR" || true
  exit 1
fi
OIDC_TOKEN="$(jq -er '.value' <<< "$OIDC_RESPONSE")"
echo "::add-mask::${OIDC_TOKEN}"

ISSUE_BODY="$(jq -nc --arg id "$RUN_ID" \
  '{run_id:$id,expires_in_seconds:3600,max_requests:24,max_output_tokens:12000}')"
ISSUE_FILE="${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.json"
ISSUE_STATUS_FILE="${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.status"
ISSUE_ERROR="${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.stderr"
ISSUE_CURL_EXIT=0
if curl --connect-timeout 10 --max-time 30 -sS \
  -o "$ISSUE_FILE" -w '%{http_code}' >"$ISSUE_STATUS_FILE" 2>"$ISSUE_ERROR" \
  -X POST "${ORIGIN}/admin/issue" \
  -H "Authorization: Bearer ${OIDC_TOKEN}" \
  -H "Content-Type: application/json" \
  --data-binary "$ISSUE_BODY"; then
  ISSUE_CURL_EXIT=0
else
  ISSUE_CURL_EXIT=$?
fi
unset OIDC_RESPONSE OIDC_TOKEN ACTIONS_ID_TOKEN_REQUEST_TOKEN ACTIONS_ID_TOKEN_REQUEST_URL
rm -f "$OIDC_ERROR"
if [[ "$ISSUE_CURL_EXIT" -ne 0 ]]; then
  echo "Gateway token issuance transport failed (curl exit ${ISSUE_CURL_EXIT})."
  sed -n '1,3p' "$ISSUE_ERROR" || true
  exit 1
fi
ISSUE_STATUS="$(cat "$ISSUE_STATUS_FILE")"
rm -f "$ISSUE_STATUS_FILE" "$ISSUE_ERROR"

if [[ "$ISSUE_STATUS" != "200" ]]; then
  echo "Gateway rejected benchmark identity (HTTP ${ISSUE_STATUS})."
  jq -c '{error}' "${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.json" 2>/dev/null || true
  exit 1
fi

RUN_TOKEN="$(jq -er '.access_token' "${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.json")"
rm -f "${RUNNER_TEMP}/gateway-issue-${CANDIDATE}.json"
echo "::add-mask::${RUN_TOKEN}"
env -i \
  PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  RUNTIME_GATEWAY_ORIGIN="$ORIGIN" \
  RUN_TOKEN="$RUN_TOKEN" \
  METRICS_PATH="$METRICS" \
  python3 benchmarks/runtime/gateway_broker.py --socket "$SOCKET" \
  >"$BROKER_LOG" 2>&1 &
BROKER_PID=$!
unset RUN_TOKEN

for _ in $(seq 1 50); do
  [[ -S "$SOCKET" ]] && break
  sleep 0.1
done
if [[ ! -S "$SOCKET" ]]; then
  echo "Local gateway broker did not create its Unix socket."
  sed -n '1,20p' "$BROKER_LOG"
  exit 1
fi

echo "Candidate=${CANDIDATE}; repetitions=3; model=@cf/zai-org/glm-4.7-flash"
for repetition in 1 2 3; do
  PROXY_NAME="benchmark-proxy-${RUN_ID}-${repetition}"
  AGENT_NAME="benchmark-agent-${RUN_ID}-${repetition}"
  OUTPUT="${RUNNER_TEMP}/${CANDIDATE}-output-${repetition}"
  SAFE_SOURCE="${RUNNER_TEMP}/${CANDIDATE}-safe-${repetition}.py"
  INSPECT_JSON="${RUNNER_TEMP}/${CANDIDATE}-inspect-${repetition}.json"
  mkdir -p "$OUTPUT"
  STARTED_AT="$(date +%s)"

  echo "=== ${CANDIDATE} repetition ${repetition}/3: starting isolated proxy ==="
  bash scripts/start_isolated_proxy.sh "$IMAGE" "$PROXY_NAME" "$SOCKET_DIR"
  docker create \
    --name "$AGENT_NAME" \
    --network "container:${PROXY_NAME}" \
    --user 10001:10001 --read-only --cap-drop ALL \
    --security-opt no-new-privileges --pids-limit 128 \
    --memory 4g --cpus 2 --ulimit nofile=1024:1024 \
    --tmpfs /tmp:rw,nosuid,nodev,size=128m,uid=10001,gid=10001 \
    --tmpfs /home/agent:rw,nosuid,nodev,size=128m,uid=10001,gid=10001 \
    --tmpfs /workspace:rw,nosuid,nodev,size=64m,uid=10001,gid=10001 \
    --tmpfs /run:rw,nosuid,nodev,size=16m,uid=10001,gid=10001 \
    --env HOME=/home/agent \
    --env LLM_API_KEY=benchmark-placeholder \
    --env LLM_MODEL=openai/@cf/zai-org/glm-4.7-flash \
    --env LLM_BASE_URL=http://127.0.0.1:8765/v1 \
    --env GATEWAY_API_KEY=benchmark-placeholder \
    --workdir /workspace --entrypoint sleep "$IMAGE" infinity >/dev/null
  docker start "$AGENT_NAME" >/dev/null
  echo "Streaming synthetic fixture into the writable tmpfs workspace (no Docker copy-to-container API)."
  tar -C "$STARTER" -cf - . |
    docker exec -i --user 10001:10001 "$AGENT_NAME" \
      python3 /opt/benchmark/seed_workspace.py
  docker exec --user 10001:10001 "$AGENT_NAME" sh -lc 'git -C /workspace init -q -b benchmark && git -C /workspace config user.name "Synthetic Benchmark" && git -C /workspace config user.email "benchmark@example.invalid" && git -C /workspace add . && GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z" git -C /workspace commit -m "Initial synthetic fixture" -q'
  PROXY_READY=0
  for _ in $(seq 1 30); do
    if docker exec --user 10001:10001 "$AGENT_NAME" python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1).read()' >/dev/null 2>&1; then
      PROXY_READY=1
      break
    fi
    sleep 0.1
  done
  if [[ "$PROXY_READY" -ne 1 ]]; then
    echo "The isolated model broker proxy did not become ready."
    docker logs "$PROXY_NAME" 2>&1 | sed -n '1,10p' || true
    exit 1
  fi
  docker exec --user 10001:10001 "$AGENT_NAME" python3 /opt/benchmark/isolation_probe.py

  echo "Isolation probe passed. Running ${CANDIDATE} agent."
  AGENT_EXIT=0
  set +e
  if [[ "$CANDIDATE" == "openhands" ]]; then
    timeout --signal=TERM --kill-after=10s 600s \
      docker exec --user 10001:10001 "$AGENT_NAME" \
      python3 /opt/benchmark/openhands_agent.py /opt/benchmark/task.md
    AGENT_EXIT=$?
  else
    timeout --signal=TERM --kill-after=10s 600s \
      docker exec --user 10001:10001 "$AGENT_NAME" /opt/benchmark/run_opencode.sh
    AGENT_EXIT=$?
  fi
  set -e
  echo "Agent process exit code: ${AGENT_EXIT}"

  docker stop --time 5 "$AGENT_NAME" >/dev/null 2>&1 || true
  docker cp "${AGENT_NAME}:/workspace/." "$OUTPUT/" >/dev/null
  docker rm -f "$AGENT_NAME" >/dev/null 2>&1 || true
  docker rm -f "$PROXY_NAME" >/dev/null 2>&1 || true
  sudo chown -hR "$(id -u):$(id -g)" "$OUTPUT"
  sudo chmod -R u+rwX "$OUTPUT" || true

  INSPECT_EXIT=0
  python3 scripts/inspect_benchmark_candidate.py \
    --starter "$STARTER" --workspace "$OUTPUT" --safe-source "$SAFE_SOURCE" \
    > "$INSPECT_JSON" || INSPECT_EXIT=$?
  cat "$INSPECT_JSON"

  EVAL_JSON='{"passed":0,"failed":0,"skipped":0,"exit_code":-1,"success":false}'
  if [[ "$INSPECT_EXIT" -eq 0 ]] && jq -e '.safe == true' "$INSPECT_JSON" >/dev/null; then
    EVAL_EXIT=0
    set +e
    EVAL_JSON="$(timeout --signal=TERM --kill-after=5s 60s \
      docker run --rm --network none --user 10001:10001 --read-only \
      --cap-drop ALL --security-opt no-new-privileges --pids-limit 64 \
      --memory 512m --cpus 1 \
      --tmpfs /tmp:rw,nosuid,nodev,size=32m,uid=10001,gid=10001 \
      --mount "type=bind,src=${SAFE_SOURCE},dst=/candidate/text_metrics.py,readonly" \
      "$EVALUATOR_IMAGE" 2>&1)"
    EVAL_EXIT=$?
    set -e
    if ! jq -e 'type == "object" and has("success")' <<< "$EVAL_JSON" >/dev/null 2>&1; then
      EVAL_JSON="$(jq -nc --argjson exit "$EVAL_EXIT" '{passed:0,failed:0,skipped:0,exit_code:$exit,success:false,evaluator_error:true}')"
    fi
    echo "$EVAL_JSON"
  else
    echo "Candidate output was unsafe or exceeded structural limits; evaluator not run."
  fi

  DURATION="$(( $(date +%s) - STARTED_AT ))"
  jq -nc \
    --arg candidate "$CANDIDATE" \
    --argjson repetition "$repetition" \
    --argjson agent_exit "$AGENT_EXIT" \
    --argjson duration "$DURATION" \
    --argjson inspect "$(cat "$INSPECT_JSON")" \
    --argjson evaluation "$EVAL_JSON" \
    '{candidate:$candidate,repetition:$repetition,agent_exit_code:$agent_exit,duration_seconds:$duration,inspection:$inspect,evaluation:$evaluation}' \
    >> "$RESULTS"
  cp "$RESULTS" "$ARTIFACT_DIR/results.jsonl"
  cp "$METRICS" "$ARTIFACT_DIR/model-usage.jsonl"
  if [[ -f "$SAFE_SOURCE" ]]; then
    cp "$SAFE_SOURCE" "$ARTIFACT_DIR/patch-rep-${repetition}.py"
  fi
  cp "$INSPECT_JSON" "$ARTIFACT_DIR/inspection-rep-${repetition}.json"

  echo "=== ${CANDIDATE} repetition ${repetition} patch ==="
  if [[ -f "$SAFE_SOURCE" ]]; then sed -n '1,220p' "$SAFE_SOURCE"; else echo "No safe candidate source was produced."; fi
done

python3 scripts/summarize_benchmark.py --candidate "$CANDIDATE" --results "$RESULTS" --usage "$METRICS" > "$ARTIFACT_DIR/summary.json"
cat "$ARTIFACT_DIR/summary.json"

if ! jq -e '
  .repetitions == 3
  and .agent_process_successes == 3
  and .safe_outputs == 3
  and .scope_compliant_outputs == 3
  and .acceptance_tests.total > 0
  and .acceptance_tests.failed == 0
  and .acceptance_tests.skipped == 0
  and .acceptance_pass_rate == 1
' "$ARTIFACT_DIR/summary.json" >/dev/null; then
  echo "::error::Benchmark candidate did not complete all repetitions with safe, scope-compliant, fully passing evaluator results."
  exit 1
fi
