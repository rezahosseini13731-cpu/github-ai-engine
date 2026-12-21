# Benchmark task: Text Metrics

Implement the public API in `src/text_metrics.py`.

## Required behavior

Create a function:

```python
def summarize_text(text: str) -> dict[str, int | str | float]:
    ...
```

Return exactly these keys:

- `word_count`: number of whitespace-separated tokens containing at least one alphanumeric character.
- `unique_word_count`: number of distinct normalized words, case-insensitive.
- `longest_word`: longest normalized word; ties are resolved by first appearance; empty input returns `""`.
- `average_word_length`: arithmetic mean of normalized word lengths; empty input returns `0.0`.

Normalization: for each whitespace-separated token, remove leading and trailing characters that are not Unicode letters or digits. Preserve internal punctuation. Normalize for uniqueness with Unicode `casefold()`. The reported longest word is the normalized original spelling from its first occurrence.

Ignore tokens that become empty after trimming. Do not mutate the input. Raise `TypeError` for non-string input.

Do not add dependencies. Keep the change focused on the requested module.
