"""Structural checks for the deliberately small single-task agent MVP."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    ".github/workflows/runtime-benchmark.yml",
    "benchmarks/tasks/text-metrics.md",
    "benchmarks/fixtures/text-metrics/src/text_metrics.py",
    "benchmarks/evaluator/test_text_metrics.py",
    "benchmarks/runtime/agent_mvp.py",
    "benchmarks/runtime/gateway_broker.py",
    "benchmarks/runtime/isolation_probe.py",
    "benchmarks/runtime/seed_workspace.py",
    "benchmarks/runtime/Dockerfile.opencode",
    "benchmarks/runtime/Dockerfile.evaluator",
    "benchmarks/runtime/evaluate_in_sandbox.py",
    "scripts/run_agent_mvp.sh",
    "scripts/inspect_benchmark_candidate.py",
    "scripts/start_isolated_proxy.sh",
)

def main() -> int:
    missing = [name for name in REQUIRED if not (ROOT / name).is_file()]
    if missing:
        print("MVP preflight failed; missing files:")
        for name in missing:
            print(f"- {name}")
        return 1

    agent = (ROOT / "benchmarks/runtime/agent_mvp.py").read_text()
    runner = (ROOT / "scripts/run_agent_mvp.sh").read_text()
    dockerfile = (ROOT / "benchmarks/runtime/Dockerfile.opencode").read_text()
    workflow = (ROOT / ".github/workflows/runtime-benchmark.yml").read_text()

    checks = (
        ("synthetic starter remains unimplemented", "NotImplementedError" in (ROOT / "benchmarks/fixtures/text-metrics/src/text_metrics.py").read_text()),
        ("task and agent API are aligned", "summarize_text" in (ROOT / "benchmarks/tasks/text-metrics.md").read_text() and "summarize_text" in agent),
        ("only the exact target path is writable", 'TARGET = "src/text_metrics.py"' in agent and "if path != TARGET" in agent),
        ("agent exposes four bounded tools", all(f'"name": "{name}"' in agent for name in ("list_files", "read_file", "write_file", "run_checks"))),
        ("agent uses only the local broker", 'API_URL = "http://127.0.0.1:8765/v1/chat/completions"' in agent),
        ("agent has a small bounded step count", "MAX_STEPS = 7" in agent),
        ("run token budget is bounded for one task", "max_requests:8,max_output_tokens:4096" in runner),
        ("candidate runs unprivileged", "USER 10001:10001" in dockerfile and "--user 10001:10001" in runner),
        ("candidate root filesystem is read-only", "--read-only" in runner),
        ("candidate capabilities are dropped", "--cap-drop ALL" in runner),
        ("candidate only shares proxy network namespace", '--network "container:$PROXY_NAME"' in runner),
        ("networkless proxy launcher is reused", 'bash scripts/start_isolated_proxy.sh ghai-opencode:mvp' in runner),
        ("fixture is streamed through safe extractor", 'tar -C "$STARTER" -cf - .' in runner and "seed_workspace.py" in runner),
        ("isolation probe runs before agent", runner.index("isolation_probe.py") < runner.index("agent_mvp.py")),
        ("output inspection enforces exact scope", "inspect_benchmark_candidate.py" in runner and ".scope_ok == true" in runner),
        ("evaluator runs with no network and read-only candidate source", "--network none" in runner and "readonly" in runner),
        ("workflow requires manual dispatch", "workflow_dispatch:" in workflow),
        ("workflow requests OIDC only", "id-token: write" in workflow and "contents: read" in workflow),
        ("workflow is one job on a disposable VM", "agent-mvp:" in workflow and "runs-on: ubuntu-24.04" in workflow and "openhands-benchmark:" not in workflow and "opencode-benchmark:" not in workflow),
        ("workflow invokes the single-task runner", "scripts/run_agent_mvp.sh" in workflow),
    )
    failed = [name for name, ok in checks if not ok]
    if failed:
        print("MVP preflight failed:")
        for name in failed:
            print(f"- {name}")
        return 1
    print("MVP preflight passed: one bounded tool-calling agent, exact file scope, isolated execution, and independent evaluator.")
    print("This structural check did not make a model request or execute candidate code.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
