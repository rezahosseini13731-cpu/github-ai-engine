"""Unit tests for the bounded experimental agent's local tool boundary."""
import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).parents[1] / "benchmarks" / "runtime" / "agent_mvp.py"
SPEC = importlib.util.spec_from_file_location("agent_mvp", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
agent = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent)


def test_agent_refuses_paths_outside_the_one_allowed_source():
    with pytest.raises(ValueError, match="Only src/text_metrics.py"):
        agent._target_path("README.md")
    with pytest.raises(ValueError):
        agent._target_path("../README.md")


def test_write_tool_can_only_write_the_task_source(tmp_path, monkeypatch):
    monkeypatch.setattr(agent, "WORKSPACE", tmp_path)
    with pytest.raises(ValueError):
        agent.execute_tool("write_file", {"path": "README.md", "content": "not allowed"})
    result = agent.execute_tool("write_file", {"path": "src/text_metrics.py", "content": "x = 1\n"})
    assert result["written"] == "src/text_metrics.py"
    assert (tmp_path / "src" / "text_metrics.py").read_text() == "x = 1\n"


def test_smoke_checks_load_the_candidate_only_inside_the_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(agent, "WORKSPACE", tmp_path)
    source = tmp_path / "src" / "text_metrics.py"
    source.parent.mkdir()
    source.write_text(
        '''def summarize_text(text):
    if not isinstance(text, str):
        raise TypeError("text must be str")
    words = []
    for token in text.split():
        start, end = 0, len(token)
        while start < end and not token[start].isalnum():
            start += 1
        while end > start and not token[end - 1].isalnum():
            end -= 1
        word = token[start:end]
        if word:
            words.append(word)
    normalized = [word.casefold() for word in words]
    longest = ""
    for word in words:
        if len(word) > len(longest):
            longest = word
    return {
        "word_count": len(words),
        "unique_word_count": len(set(normalized)),
        "longest_word": longest,
        "average_word_length": sum(map(len, words)) / len(words) if words else 0.0,
    }
''',
        encoding="utf-8",
    )
    assert agent._smoke_checks() == {"passed": True, "checks": 6}
