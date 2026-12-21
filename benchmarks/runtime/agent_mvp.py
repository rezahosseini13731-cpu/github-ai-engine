"""Tiny tool-calling coding agent for one isolated synthetic task.

The model never receives credentials or filesystem access. It can only invoke
four bounded tools implemented here inside the disposable candidate container.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "http://127.0.0.1:8765/v1/chat/completions"
API_KEY = "benchmark-placeholder"
MODEL = "@cf/zai-org/glm-4.7-flash"
WORKSPACE = Path("/workspace").resolve()
TARGET = "src/text_metrics.py"
MAX_STEPS = 7
MAX_FILE_BYTES = 16_000

TOOLS = [
    {"type": "function", "function": {"name": "list_files", "description": "List files in the task workspace.", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read the starter source file.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "write_file", "description": "Write the implementation to src/text_metrics.py only.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "run_checks", "description": "Run a small fixed smoke-test suite against the implementation.", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
]

SYSTEM = """You are a small coding agent working only on a synthetic Python exercise.
Use tools to inspect the starter, implement the requested function, and run checks.
You may edit ONLY src/text_metrics.py. Do not edit README, tests, config, or other files.
Do not use shell, network, package installation, git, or external tools.
Read the task file and implement exactly its requirements. Use write_file, then run_checks.
If checks fail, fix the source and run checks again. Stop when checks pass.
The task is in the user message. Be concise. You must use tools; prose alone is not completion."""


def _target_path(path: str) -> Path:
    if path != TARGET:
        raise ValueError("Only src/text_metrics.py may be accessed.")
    resolved = (WORKSPACE / path).resolve()
    if WORKSPACE not in resolved.parents:
        raise ValueError("Path escaped workspace.")
    return resolved


def _smoke_checks() -> dict:
    source = _target_path(TARGET)
    if not source.is_file() or source.stat().st_size > MAX_FILE_BYTES:
        return {"passed": False, "error": "source missing or too large"}
    spec = importlib.util.spec_from_file_location("candidate_text_metrics", source)
    if spec is None or spec.loader is None:
        return {"passed": False, "error": "cannot load candidate module"}
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        fn = module.summarize_text
        result = fn("Red red BLUE")
        assert result["word_count"] == 3
        assert result["unique_word_count"] == 2
        assert result["longest_word"] == "BLUE"
        assert abs(result["average_word_length"] - (10 / 3)) < 1e-9
        unicode_result = fn("  !!!  café, CAFÉ؟  naïve—word  ")
        assert unicode_result["word_count"] == 3
        assert unicode_result["unique_word_count"] == 2
        assert unicode_result["longest_word"] == "naïve—word"
        assert fn("pear plum")["longest_word"] == "pear"
        assert fn("") == {"word_count": 0, "unique_word_count": 0, "longest_word": "", "average_word_length": 0.0}
        try:
            fn(None)
        except TypeError:
            pass
        else:
            raise AssertionError("non-string input did not raise TypeError")
        original = "Hello, world!"
        fn(original)
        assert original == "Hello, world!"
    except Exception as exc:
        return {"passed": False, "error": f"{type(exc).__name__}: {str(exc)[:240]}"}
    return {"passed": True, "checks": 6}


def execute_tool(name: str, arguments: dict) -> dict:
    if not isinstance(arguments, dict):
        return {"error": "arguments must be an object"}
    if name == "list_files":
        files = sorted(p.relative_to(WORKSPACE).as_posix() for p in WORKSPACE.rglob("*") if p.is_file() and ".git" not in p.parts)
        return {"files": files[:30]}
    if name == "read_file":
        path = _target_path(arguments.get("path", ""))
        if not path.is_file():
            return {"error": "file not found"}
        return {"content": path.read_text(encoding="utf-8")[:MAX_FILE_BYTES]}
    if name == "write_file":
        path = _target_path(arguments.get("path", ""))
        content = arguments.get("content")
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE_BYTES:
            return {"error": "content must be UTF-8 text under 16 KB"}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"written": TARGET, "bytes": path.stat().st_size}
    if name == "run_checks":
        return _smoke_checks()
    return {"error": "tool not allowed"}


def request_model(messages: list[dict]) -> dict:
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "max_tokens": 512,
        "temperature": 0,
    }).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=body,
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=100) as response:
            raw = response.read(1_048_577)
    except urllib.error.HTTPError as exc:
        detail = exc.read(2048).decode("utf-8", "replace")
        raise RuntimeError(f"model gateway HTTP {exc.code}: {detail}") from exc
    if len(raw) > 1_048_576:
        raise RuntimeError("model response exceeded 1 MiB")
    payload = json.loads(raw)
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise RuntimeError("model response had no choices")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise RuntimeError("model response had no message")
    return message


def main() -> None:
    task_path = Path(sys.argv[1] if len(sys.argv) > 1 else "/opt/benchmark/task.md")
    task = task_path.read_text(encoding="utf-8")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}]
    checks_passed = False
    for _ in range(MAX_STEPS):
        message = request_model(messages)
        calls = message.get("tool_calls") or []
        if not calls:
            if checks_passed:
                print("AGENT_MVP_SUCCESS")
                return
            raise RuntimeError("model stopped without completing tool-based implementation and checks")
        messages.append({"role": "assistant", "content": message.get("content"), "tool_calls": calls})
        for call in calls:
            function = call.get("function", {})
            name = function.get("name")
            try:
                raw_arguments = function.get("arguments") or "{}"
                arguments = raw_arguments if isinstance(raw_arguments, dict) else json.loads(raw_arguments)
                result = execute_tool(name, arguments)
            except Exception as exc:
                result = {"error": f"{type(exc).__name__}: {str(exc)[:240]}"}
            if name == "run_checks" and result.get("passed") is True:
                checks_passed = True
            messages.append({
                "role": "tool",
                "tool_call_id": call.get("id", ""),
                "content": json.dumps(result, ensure_ascii=False),
            })
        if checks_passed:
            print("AGENT_MVP_SUCCESS")
            return
    if not checks_passed:
        raise RuntimeError("agent reached the step limit before checks passed")
    print("AGENT_MVP_SUCCESS")


if __name__ == "__main__":
    main()
