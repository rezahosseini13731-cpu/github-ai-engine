from __future__ import annotations
import pytest
from benchmarks.runtime.gateway_broker import (
    MODEL, extract_usage, normalize_payload, validate_origin,
)

def test_normalizes_openhands_model_alias_and_caps_output_tokens():
    body = normalize_payload({
        "model": f"openai/{MODEL}",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 2048,
    })
    assert body["model"] == MODEL
    assert body["max_tokens"] == 512
    assert "max_completion_tokens" not in body

def test_rejects_non_allowlisted_model():
    with pytest.raises(ValueError, match="allowlisted"):
        normalize_payload({"model": "other-model", "messages": [{"role": "user", "content": "x"}]})

def test_rejects_empty_messages():
    with pytest.raises(ValueError, match="messages"):
        normalize_payload({"model": MODEL, "messages": []})

def test_rejects_boolean_token_limit():
    with pytest.raises(ValueError, match="positive integer"):
        normalize_payload({"model": MODEL, "messages": [{"role": "user", "content": "x"}], "max_tokens": True})

def test_gateway_origin_is_exact_https_worker():
    assert validate_origin("https://hosseini-runtime-gateway.rezahosseini1373-1.workers.dev/") == \
        "https://hosseini-runtime-gateway.rezahosseini1373-1.workers.dev"
    with pytest.raises(ValueError):
        validate_origin("https://example.com")

def test_extracts_usage_from_non_stream_response():
    payload = b'{"usage":{"prompt_tokens":12,"completion_tokens":9,"total_tokens":21},"choices":[{"finish_reason":"stop"}]}'
    usage = extract_usage("application/json", payload)
    assert usage["prompt_tokens"] == 12
    assert usage["completion_tokens"] == 9
    assert usage["total_tokens"] == 21
    assert usage["finish_reason"] == "stop"

def test_extracts_usage_from_server_sent_events():
    payload = (
        b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n'
        b'data: {"choices":[{"finish_reason":"stop"}],"usage":{"prompt_tokens":4,"completion_tokens":6,"total_tokens":10}}\n\n'
        b'data: [DONE]\n\n'
    )
    usage = extract_usage("text/event-stream", payload)
    assert usage["prompt_tokens"] == 4
    assert usage["completion_tokens"] == 6
    assert usage["finish_reason"] == "stop"
