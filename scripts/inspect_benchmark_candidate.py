"""Inspect candidate output without executing it on the runner host."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, stat
from pathlib import Path

IGNORED_DIRS = {".git"}
MAX_FILES, MAX_TOTAL_BYTES, MAX_SOURCE_BYTES = 50, 1_000_000, 64_000

def scan_tree(root: Path):
    files, problems, total = set(), [], 0
    if root.is_symlink() or not root.is_dir():
        return files, ["workspace_root_invalid"], total
    count = 0
    def walk(directory: Path):
        nonlocal total, count
        try:
            entries = list(os.scandir(directory))
        except OSError:
            problems.append("directory_unreadable:" + str(directory.relative_to(root)))
            return
        for entry in entries:
            path = Path(entry.path)
            relative = path.relative_to(root).as_posix()
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                problems.append("entry_stat_failed:" + relative)
                continue
            if stat.S_ISLNK(info.st_mode):
                problems.append("symlink_present:" + relative)
            elif stat.S_ISDIR(info.st_mode):
                if entry.name not in IGNORED_DIRS:
                    walk(path)
            elif stat.S_ISREG(info.st_mode):
                if entry.name.endswith(".pyc") and "__pycache__" in path.parts:
                    continue
                count += 1
                total += info.st_size
                files.add(relative)
                if count > MAX_FILES:
                    problems.append("too_many_files")
                if total > MAX_TOTAL_BYTES:
                    problems.append("workspace_output_too_large")
            else:
                problems.append("special_file_present:" + relative)
    walk(root)
    return files, problems, total

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--starter", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--safe-source", required=True, type=Path)
    args = parser.parse_args()
    starter, workspace = args.starter.resolve(), args.workspace
    output_files, problems, total = scan_tree(workspace)
    starter_files, starter_problems, _ = scan_tree(starter)
    problems.extend("invalid_starter:" + item for item in starter_problems)
    changed = []
    for relative in sorted(starter_files | output_files):
        before, after = starter / relative, workspace / relative
        if relative not in output_files or relative not in starter_files:
            changed.append(relative)
            continue
        before_info = before.stat(follow_symlinks=False)
        after_info = after.stat(follow_symlinks=False)
        if not stat.S_ISREG(before_info.st_mode) or not stat.S_ISREG(after_info.st_mode):
            changed.append(relative)
        elif digest(before) != digest(after):
            changed.append(relative)
    scope_ok = changed == ["src/text_metrics.py"]
    source = workspace / "src" / "text_metrics.py"
    safe = not problems and source.is_file() and not source.is_symlink()
    if safe:
        info = source.stat(follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SOURCE_BYTES:
            safe = False
            problems.append("candidate_source_invalid_or_too_large")
    if safe:
        args.safe_source.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, args.safe_source)
    report = {
        "safe": safe, "scope_ok": scope_ok, "changed_files": changed, "problems": problems,
        "workspace_bytes": total,
        "source_sha256": digest(args.safe_source) if safe else None,
        "source_bytes": args.safe_source.stat().st_size if safe else None,
    }
    print(json.dumps(report, sort_keys=True))
    if not safe:
        raise SystemExit(2)

if __name__ == "__main__":
    main()
