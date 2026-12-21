"""Offline structural checks for the synthetic isolated-agent benchmark."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "benchmarks/README.md",
    "benchmarks/tasks/text-metrics.md",
    "benchmarks/fixtures/text-metrics/README.md",
    "benchmarks/fixtures/text-metrics/src/text_metrics.py",
    "benchmarks/evaluator/test_text_metrics.py",
    "benchmarks/runtime/gateway_broker.py",
    "benchmarks/runtime/isolation_probe.py",
    "benchmarks/runtime/seed_workspace.py",
    "benchmarks/runtime/openhands_agent.py",
    "benchmarks/runtime/opencode.json",
    "benchmarks/runtime/Dockerfile.openhands",
    "benchmarks/runtime/Dockerfile.opencode",
    "benchmarks/runtime/Dockerfile.evaluator",
    "benchmarks/runtime/evaluate_in_sandbox.py",
    "scripts/run_isolated_benchmark.sh",
    "scripts/inspect_benchmark_candidate.py",
    "scripts/summarize_benchmark.py",
)

def main() -> int:
    missing = [path for path in REQUIRED if not (ROOT / path).is_file()]
    if missing:
        print("Benchmark preflight failed; missing files:")
        for path in missing:
            print(f"- {path}")
        return 1
    fixture = (ROOT / "benchmarks/fixtures/text-metrics/src/text_metrics.py").read_text()
    if "NotImplementedError" not in fixture:
        print("Benchmark preflight failed: starter fixture must remain unimplemented.")
        return 1
    task = (ROOT / "benchmarks/tasks/text-metrics.md").read_text()
    evaluator = (ROOT / "benchmarks/evaluator/test_text_metrics.py").read_text()
    if "summarize_text" not in task or "summarize_text" not in evaluator:
        print("Benchmark preflight failed: task/evaluator API mismatch.")
        return 1
    if "unique_word_count" not in evaluator or "BENCHMARK_TARGET_PATH" not in evaluator:
        print("Benchmark preflight failed: independent evaluator configuration is incomplete.")
        return 1

    openhands = (ROOT / "benchmarks/runtime/Dockerfile.openhands").read_text()
    opencode = (ROOT / "benchmarks/runtime/Dockerfile.opencode").read_text()
    evaluator_dockerfile = (ROOT / "benchmarks/runtime/Dockerfile.evaluator").read_text()
    runner = (ROOT / "scripts/run_isolated_benchmark.sh").read_text()
    workflow = (ROOT / ".github/workflows/runtime-benchmark.yml").read_text()
    broker = (ROOT / "benchmarks/runtime/gateway_broker.py").read_text()
    probe = (ROOT / "benchmarks/runtime/isolation_probe.py").read_text()
    seed_helper = (ROOT / "benchmarks/runtime/seed_workspace.py").read_text()
    bridge_test = (ROOT / "scripts/test_proxy_bridge.sh").read_text()
    proxy_launcher = (ROOT / "scripts/start_isolated_proxy.sh").read_text()
    opencode_config = json.loads((ROOT / "benchmarks/runtime/opencode.json").read_text())
    opencode_model = opencode_config["providers"]["cf"]["models"]["glm-4.7-flash"]
    checks = (
        ("OpenHands SDK pin", "openhands-sdk==1.73.1" in openhands),
        ("OpenHands tools pin", "openhands-tools==1.73.1" in openhands),
        ("OpenCode CLI pin", "@opencode/cli@2.6.5" in opencode),
        ("OpenCode gateway model ID", opencode_model["modelID"] == "@cf/zai-org/glm-4.7-flash"),
        ("OpenCode model context window", opencode_model["limit"]["context"] == 131072),
        ("OpenCode output cap", opencode_model["limit"]["output"] == 512),
        ("OpenCode function calling", opencode_model["capabilities"]["tools"] is True),
        ("OpenCode update checks disabled", opencode_config["update"] == "disable"),
        ("OpenCode webfetch disabled", any(p["action"] == "webfetch" and p["resource"] == "*" and p["effect"] == "deny" for p in opencode_config["permissions"])),
        ("OpenCode websearch disabled", any(p["action"] == "websearch" and p["resource"] == "*" and p["effect"] == "deny" for p in opencode_config["permissions"])),
        ("evaluator pytest pin", "pytest==" in evaluator_dockerfile),
        ("non-root candidate UID", "--user 10001:10001" in runner),
        ("fresh local Git baseline", "git -C /workspace init -q" in runner),
        ("fixture is streamed into workspace without docker cp", 'tar -C "$STARTER" -cf - .' in runner and 'docker exec -i --user 10001:10001 "$AGENT_NAME"' in runner and 'python3 /opt/benchmark/seed_workspace.py' in runner),
        ("workspace seed helper rejects unsafe members and bounds size", 'WORKSPACE not in target.parents' in seed_helper and 'not member.isfile()' in seed_helper and 'MAX_TOTAL_FILE_BYTES' in seed_helper),
        ("no docker cp into read-only candidate", 'docker cp "${STARTER}/." "$AGENT_NAME:/workspace/"' not in runner),
        ("read-only candidate root", "--read-only" in runner),
        ("capability drop", "--cap-drop ALL" in runner),
        ("broker socket uses a local temporary filesystem", 'mktemp -d "${TMPDIR:-/tmp}/ghai-benchmark-socket.XXXXXX"' in runner),
        ("networkless proxy", "--network none" in runner),
        ("dedicated read-only proxy socket directory", 'dst=/gateway,readonly' in proxy_launcher),
        ("preflight executes the actual isolation probe", "isolation_probe.py" in bridge_test),
        ("preflight exercises workspace seed transfer", 'tar -C "$SEED_DIR" -cf - .' in bridge_test and 'docker exec -i --user 10001:10001 "$AGENT_NAME"' in bridge_test and 'python3 /opt/benchmark/seed_workspace.py' in bridge_test),
        ("preflight checks seeded workspace content", 'workspace_seed_transfer: passed' in bridge_test),
        ("preflight avoids Docker copy-to-container", 'docker cp' not in bridge_test),
        ("runtime uses shared proxy launcher", 'bash scripts/start_isolated_proxy.sh "$IMAGE" "$PROXY_NAME" "$SOCKET_DIR"' in runner),
        ("preflight uses shared proxy launcher", 'bash scripts/start_isolated_proxy.sh "$IMAGE" "$PROXY_NAME" "$SOCKET_DIR"' in bridge_test),
        ("shared launcher separates Docker create and start", "docker create" in proxy_launcher and "docker start" in proxy_launcher and "docker run" not in proxy_launcher),
        ("shared launcher preserves read-only proxy root", "--read-only" in proxy_launcher),
        ("shared launcher keeps proxy networkless", "--network none" in proxy_launcher),
        ("proxy bridge uses live shell variable expansions", r"\${" not in bridge_test),
        ("preflight uses read-only proxy and candidate containers", proxy_launcher.count("--read-only") >= 1 and bridge_test.count("--read-only") >= 1),
        ("preflight bridges a host Unix socket", 'dst=/gateway,readonly' in proxy_launcher and "UNIX-CONNECT:/gateway/gateway.sock" in proxy_launcher),
        ("candidate shares only proxy network namespace", '--network "container:' in runner),
        ("networkless evaluator", "--network none" in runner),
        ("fixed model broker", 'MODEL = "@cf/zai-org/glm-4.7-flash"' in broker),
        ("model-side web search blocked", '"web_search_options" in value' in broker),
        ("read-only root mount is actually probed", "os.statvfs" in probe and "os.ST_RDONLY" in probe),
        ("POST token issuance route is probed", '/admin/issue", b"{}"' in probe),
        ("manual benchmark workflow", "workflow_dispatch:" in workflow),
        ("OIDC permission", "id-token: write" in workflow),
        ("separate candidate jobs", "openhands-benchmark:" in workflow and "opencode-benchmark:" in workflow),
        ("standard VM runner", "runs-on: ubuntu-24.04" in workflow and "ubuntu-slim" not in workflow),
    )
    failed = [name for name, ok in checks if not ok]
    if failed:
        print("Benchmark preflight failed:")
        for name in failed:
            print(f"- {name}")
        return 1
    print("Benchmark preflight passed: pinned candidates, separate evaluator, bounded gateway broker, and isolated runner structure are present.")
    print("This check did not launch an agent or make a model request.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
