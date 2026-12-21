#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:?candidate image tag required}"
: "${RUNTIME_GATEWAY_ORIGIN:?RUNTIME_GATEWAY_ORIGIN is required}"
WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ghai-proxy.XXXXXX")"
SOCKET_DIR="${WORK_DIR}/socket"
mkdir -m 755 "$SOCKET_DIR"
SOCKET="${SOCKET_DIR}/gateway.sock"
METRICS="${WORK_DIR}/gateway.jsonl"
BROKER_LOG="${WORK_DIR}/gateway.log"
SUFFIX="preflight-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
PROXY_NAME="benchmark-proxy-${SUFFIX}"
AGENT_NAME="benchmark-agent-${SUFFIX}"
BROKER_PID=""

cleanup() {
  docker rm -f "$AGENT_NAME" "$PROXY_NAME" >/dev/null 2>&1 || true
  if [[ -n "$BROKER_PID" ]]; then
    kill "$BROKER_PID" >/dev/null 2>&1 || true
  fi
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

: > "$METRICS"
env -i PATH="$PATH" \
  RUNTIME_GATEWAY_ORIGIN="$RUNTIME_GATEWAY_ORIGIN" \
  RUN_TOKEN="preflight-placeholder" \
  METRICS_PATH="$METRICS" \
  python3 benchmarks/runtime/gateway_broker.py --socket "$SOCKET" \
  >"$BROKER_LOG" 2>&1 &
BROKER_PID=$!

for _ in $(seq 1 50); do
  [[ -S "$SOCKET" ]] && break
  sleep 0.1
done
if [[ ! -S "$SOCKET" ]]; then
  echo "Preflight broker did not create its Unix socket."
  sed -n '1,20p' "$BROKER_LOG"
  exit 1
fi

bash scripts/start_isolated_proxy.sh "$IMAGE" "$PROXY_NAME" "$SOCKET_DIR"

docker create \
  --name "$AGENT_NAME" \
  --network "container:${PROXY_NAME}" \
  --user 10001:10001 --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 128 \
  --memory 512m --cpus 1 --ulimit nofile=1024:1024 \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m,uid=10001,gid=10001 \
  --tmpfs /home/agent:rw,nosuid,nodev,size=32m,uid=10001,gid=10001 \
  --tmpfs /workspace:rw,nosuid,nodev,size=16m,uid=10001,gid=10001 \
  --tmpfs /run:rw,nosuid,nodev,size=8m,uid=10001,gid=10001 \
  --env HOME=/home/agent \
  --env LLM_API_KEY=benchmark-placeholder \
  --env LLM_MODEL=openai/@cf/zai-org/glm-4.7-flash \
  --env LLM_BASE_URL=http://127.0.0.1:8765/v1 \
  --env GATEWAY_API_KEY=benchmark-placeholder \
  --workdir /workspace --entrypoint sleep "$IMAGE" infinity >/dev/null
docker start "$AGENT_NAME" >/dev/null

READY=0
for _ in $(seq 1 30); do
  if docker exec --user 10001:10001 "$AGENT_NAME" \
    python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1).read()' \
    >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.1
done
if [[ "$READY" -ne 1 ]]; then
  echo "Preflight proxy bridge did not become ready for ${IMAGE}."
  docker logs "$PROXY_NAME" 2>&1 | sed -n '1,20p' || true
  exit 1
fi

SEED_DIR="${WORK_DIR}/seed"
mkdir -p "$SEED_DIR"
printf 'isolated workspace seed passed\\n' > "$SEED_DIR/seed-probe.txt"
echo "Testing read-only candidate workspace seeding through docker exec stdin."
tar -C "$SEED_DIR" -cf - . |
  docker exec -i --user 10001:10001 "$AGENT_NAME" \
    python3 -c 'import sys, tarfile; tarfile.open(fileobj=sys.stdin.buffer, mode="r|").extractall("/workspace", filter="data")'
docker exec --user 10001:10001 "$AGENT_NAME" \
  python3 -c 'from pathlib import Path; p=Path("/workspace/seed-probe.txt"); assert p.read_text(encoding="utf-8") == "isolated workspace seed passed\\n"; print("workspace_seed_transfer: passed")'
docker exec --user 10001:10001 "$AGENT_NAME" \
  sh -lc 'git -C /workspace init -q -b benchmark && git -C /workspace add . && git -C /workspace -c user.name="Synthetic Benchmark" -c user.email="benchmark@example.invalid" commit -m "Seed preflight" -q'

echo "Running adversarial isolation probe for ${IMAGE}."
docker exec --user 10001:10001 "$AGENT_NAME" python3 /opt/benchmark/isolation_probe.py
