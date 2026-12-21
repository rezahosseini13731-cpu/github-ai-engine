"""Offline structural checks for the synthetic runtime benchmark."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "benchmarks/README.md",
    "benchmarks/tasks/text-metrics.md",
    "benchmarks/fixtures/text-metrics/README.md",
    "benchmarks/fixtures/text-metrics/src/text_metrics.py",
    "benchmarks/evaluator/test_text_metrics.py",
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

    print("Benchmark preflight passed: synthetic fixture and independent evaluator are present.")
    print("No agent was launched; no model request or code execution was performed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
