#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:?candidate image required}"
PROXY_NAME="${2:?proxy container name required}"
SOCKET_DIR="${3:?host socket directory required}"
SOCKET="${SOCKET_DIR}/gateway.sock"
DOCKER_ERROR="$(mktemp "${TMPDIR:-/tmp}/ghai-docker-proxy.XXXXXX")"
cleanup() { rm -f "$DOCKER_ERROR"; }
trap cleanup EXIT

echo "Docker client/server versions:"
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}' || docker version
echo "Proxy socket mount source:"
stat -Lc 'path=%n type=%F mode=%a uid=%u gid=%g' "$SOCKET_DIR" "$SOCKET"

echo "Creating isolated proxy container (read-only root, no network)."
if ! docker create \
  --name "$PROXY_NAME" --network none --user 10002:10002 --read-only \
  --cap-drop ALL --security-opt no-new-privileges --pids-limit 32 \
  --memory 128m --cpus 0.25 \
  --mount "type=bind,src=${SOCKET_DIR},dst=/gateway,readonly" \
  --entrypoint socat "$IMAGE" \
  TCP-LISTEN:8765,bind=127.0.0.1,reuseaddr,fork UNIX-CONNECT:/gateway/gateway.sock \
  >/dev/null 2>"$DOCKER_ERROR"; then
  echo "docker create failed for isolated proxy:"
  sed -n '1,40p' "$DOCKER_ERROR"
  docker info --format 'server={{.ServerVersion}} driver={{.Driver}} security={{json .SecurityOptions}}' || true
  exit 1
fi

echo "Starting isolated proxy container."
if ! docker start "$PROXY_NAME" >/dev/null 2>"$DOCKER_ERROR"; then
  echo "docker start failed for isolated proxy:"
  sed -n '1,40p' "$DOCKER_ERROR"
  docker inspect "$PROXY_NAME" --format 'state={{json .State}} mounts={{json .Mounts}}' || true
  docker logs "$PROXY_NAME" 2>&1 | sed -n '1,40p' || true
  exit 1
fi
echo "Isolated proxy started: $PROXY_NAME"
