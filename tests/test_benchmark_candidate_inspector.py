from __future__ import annotations
import json
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "inspect_benchmark_candidate.py"

def make_fixture(root: Path) -> None:
    (root / "src").mkdir(parents=True)
    (root / "README.md").write_text("synthetic fixture\n", encoding="utf-8")
    (root / "src" / "text_metrics.py").write_text(
        "def summarize_text(text):\n    raise NotImplementedError\n", encoding="utf-8"
    )

def run_inspector(starter: Path, workspace: Path, safe_source: Path):
    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--starter", str(starter),
            "--workspace", str(workspace),
            "--safe-source", str(safe_source),
        ],
        capture_output=True, text=True, check=False,
    )
    return result.returncode, json.loads(result.stdout)

def test_accepts_safe_source_only_change(tmp_path: Path):
    starter, workspace = tmp_path / "starter", tmp_path / "workspace"
    make_fixture(starter)
    shutil.copytree(starter, workspace)
    (workspace / "src" / "text_metrics.py").write_text(
        "def summarize_text(text):\n    return {}\n", encoding="utf-8"
    )
    safe_source = tmp_path / "safe.py"
    exit_code, report = run_inspector(starter, workspace, safe_source)
    assert exit_code == 0
    assert report["safe"] is True
    assert report["scope_ok"] is True
    assert report["changed_files"] == ["src/text_metrics.py"]
    assert safe_source.read_text(encoding="utf-8") == (workspace / "src" / "text_metrics.py").read_text(encoding="utf-8")

def test_rejects_symlink_without_following_it(tmp_path: Path):
    starter, workspace = tmp_path / "starter", tmp_path / "workspace"
    make_fixture(starter)
    shutil.copytree(starter, workspace)
    outside = tmp_path / "outside.py"
    outside.write_text("not candidate source\n", encoding="utf-8")
    source = workspace / "src" / "text_metrics.py"
    source.unlink()
    source.symlink_to(outside)
    safe_source = tmp_path / "safe.py"
    exit_code, report = run_inspector(starter, workspace, safe_source)
    assert exit_code == 2
    assert report["safe"] is False
    assert any("symlink_present" in item for item in report["problems"])
    assert not safe_source.exists()

def test_flags_extra_files_as_scope_violation_but_keeps_safe_source(tmp_path: Path):
    starter, workspace = tmp_path / "starter", tmp_path / "workspace"
    make_fixture(starter)
    shutil.copytree(starter, workspace)
    (workspace / "src" / "text_metrics.py").write_text(
        "def summarize_text(text):\n    return {}\n", encoding="utf-8"
    )
    (workspace / "notes.txt").write_text("unrequested file\n", encoding="utf-8")
    safe_source = tmp_path / "safe.py"
    exit_code, report = run_inspector(starter, workspace, safe_source)
    assert exit_code == 0
    assert report["safe"] is True
    assert report["scope_ok"] is False
    assert "notes.txt" in report["changed_files"]
    assert safe_source.exists()


def test_ignores_only_root_git_metadata(tmp_path: Path):
    starter, workspace = tmp_path / "starter", tmp_path / "workspace"
    make_fixture(starter)
    shutil.copytree(starter, workspace)
    (workspace / "src" / "text_metrics.py").write_text(
        "def summarize_text(text):\n    return {}\n", encoding="utf-8"
    )
    (workspace / ".git").mkdir()
    (workspace / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (workspace / "src" / ".git").mkdir()
    (workspace / "src" / ".git" / "unexpected.txt").write_text("extra\n", encoding="utf-8")
    safe_source = tmp_path / "safe.py"
    exit_code, report = run_inspector(starter, workspace, safe_source)
    assert exit_code == 0
    assert report["safe"] is True
    assert report["scope_ok"] is False
    assert "src/.git/unexpected.txt" in report["changed_files"]
    assert ".git/config" not in report["changed_files"]
