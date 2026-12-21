"""Independent acceptance tests; keep outside the agent workspace."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

DEFAULT_MODULE_PATH = (
    Path(__file__).parents[1]
    / "fixtures"
    / "text-metrics"
    / "src"
    / "text_metrics.py"
)
MODULE_PATH = Path(os.environ.get("BENCHMARK_TARGET_PATH", str(DEFAULT_MODULE_PATH)))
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
    assert result["unique_word_count"] == 2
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


def test_internal_punctuation_and_numeric_tokens_are_preserved():
    result = MODULE.summarize_text("...A-B... 123 !!! x_y")
    assert result == {
        "word_count": 3,
        "unique_word_count": 3,
        "longest_word": "A-B",
        "average_word_length": 3.0,
    }


def test_unicode_casefold_is_used_for_uniqueness():
    result = MODULE.summarize_text("Straße STRASSE")
    assert result["word_count"] == 2
    assert result["unique_word_count"] == 1
    assert result["longest_word"] == "Straße"
    assert result["average_word_length"] == 6.5
