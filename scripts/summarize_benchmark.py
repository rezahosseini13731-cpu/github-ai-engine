"""Summarize candidate correctness, isolation-run metrics, and model usage."""
from __future__ import annotations
import argparse, json, statistics
from pathlib import Path

def read_jsonl(path: Path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows

def total(rows, key):
    return sum(value for row in rows if isinstance((value := row.get(key)), (int, float)))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--usage", required=True, type=Path)
    args = parser.parse_args()
    runs, usage = read_jsonl(args.results), read_jsonl(args.usage)
    passed = sum(int((r.get("evaluation") or {}).get("passed", 0)) for r in runs)
    failed = sum(int((r.get("evaluation") or {}).get("failed", 0)) for r in runs)
    skipped = sum(int((r.get("evaluation") or {}).get("skipped", 0)) for r in runs)
    total_tests = passed + failed + skipped
    durations = [r.get("duration_seconds", 0) for r in runs]
    prompt_tokens = total(usage, "prompt_tokens")
    completion_tokens = total(usage, "completion_tokens")
    pricing_complete = bool(usage) and all(
        isinstance(row.get("prompt_tokens"), (int, float))
        and isinstance(row.get("completion_tokens"), (int, float))
        for row in usage
    )
    indicative_cost = (prompt_tokens * 0.0605 + completion_tokens * 0.40) / 1_000_000
    summary = {
        "candidate": args.candidate,
        "repetitions": len(runs),
        "agent_process_successes": sum(r.get("agent_exit_code") == 0 for r in runs),
        "safe_outputs": sum((r.get("inspection") or {}).get("safe") is True for r in runs),
        "scope_compliant_outputs": sum((r.get("inspection") or {}).get("scope_ok") is True for r in runs),
        "acceptance_tests": {"passed": passed, "failed": failed, "skipped": skipped, "total": total_tests},
        "acceptance_pass_rate": round(passed / total_tests, 4) if total_tests else 0.0,
        "duration_seconds": {"total": sum(durations), "mean": round(statistics.mean(durations), 2) if durations else None},
        "model_usage": {
            "requests": len(usage),
            "http_successes": sum(r.get("status") == 200 for r in usage),
            "http_failures": sum(r.get("status") != 200 for r in usage),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total(usage, "total_tokens"),
            "neurons": total(usage, "neurons"),
            "indicative_published_rate_cost_usd": round(indicative_cost, 8) if pricing_complete else None,
            "pricing_estimate_complete": pricing_complete,
            "pricing_rates_checked_utc": "2026-12-21",
            "mean_request_latency_ms": round(statistics.mean([r["latency_ms"] for r in usage if isinstance(r.get("latency_ms"), (int, float))]), 2)
                if any(isinstance(r.get("latency_ms"), (int, float)) for r in usage) else None,
        },
        "runs": runs,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
