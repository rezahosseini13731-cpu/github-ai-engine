#!/bin/sh
set -eu
PROMPT="$(cat /opt/benchmark/task.md)"
exec opencode run --model cf/glm-4.7-flash --agent build --format json "$PROMPT"
