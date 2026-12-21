"""Execute untrusted candidate code only inside the no-network evaluator container."""
from __future__ import annotations
import contextlib, io, json, os, pytest

class ResultCounter:
    def __init__(self) -> None:
        self.passed = self.failed = self.skipped = 0
    def pytest_runtest_logreport(self, report) -> None:
        if report.when != "call":
            return
        if report.passed:
            self.passed += 1
        elif report.failed:
            self.failed += 1
        elif report.skipped:
            self.skipped += 1

def main() -> None:
    os.environ["BENCHMARK_TARGET_PATH"] = "/candidate/text_metrics.py"
    counter = ResultCounter()
    captured_out, captured_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(captured_out), contextlib.redirect_stderr(captured_err):
        exit_code = int(pytest.main(["-q", "/opt/evaluator/test_text_metrics.py"], plugins=[counter]))
    print(json.dumps({
        "passed": counter.passed, "failed": counter.failed, "skipped": counter.skipped,
        "exit_code": exit_code, "success": exit_code == 0 and counter.failed == 0,
    }, sort_keys=True))
    if exit_code != 0:
        raise SystemExit(exit_code)

if __name__ == "__main__":
    main()
