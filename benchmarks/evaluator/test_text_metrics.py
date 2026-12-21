"""Independent acceptance tests; keep outside the agent workspace."""

import importlib.util
from pathlib import Path

import pytest


MODULE_PATH = (
    Path(__file__).parents[1]
    / "fixtures"
    / "text-metrics"
    / "src"
    / "text_metrics.py"
)
SPEC = importlib.util.spec_from_file_location("text_metrics", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_counts_words_and_unique_words_case_insensitively():
    assert MODULE.summarize_text("Red red BLUE") == {
        "word_count": 3,
        "unique_word_count": 2,
        "longest_word": "BLUE",
        "average_word_length": pytest.approx(10 / 3),
    }


def test_trims_unicode_punctuation_and_ignores_empty_tokens():
    result = MODULE.summarize_text("  !!!  café, CAFÉ؟  naïve—word  ")
    assert result["word_count"] == 3
    assert result["unique_word_count"] == 3
    assert result["longest_word"] == "naïve—word"


def test_longest_tie_uses_first_appearance():
    assert MODULE.summarize_text("pear plum")["longest_word"] == "pear"


def test_empty_and_punctuation_only_inputs():
    assert MODULE.summarize_text("") == {
        "word_count": 0,
        "unique_word_count": 0,
        "longest_word": "",
        "average_word_length": 0.0,
    }
    assert MODULE.summarize_text(" !!! ... ")["word_count"] == 0


def test_non_string_raises_type_error():
    with pytest.raises(TypeError):
        MODULE.summarize_text(None)


def test_does_not_mutate_input():
    original = "Hello, world!"
    MODULE.summarize_text(original)
    assert original == "Hello, world!"
