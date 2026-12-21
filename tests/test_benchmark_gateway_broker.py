from __future__ import annotations
import importlib.util
from pathlib import Path
import pytest

BROKER_PATH = Path(__file__).parents[1] / "benchmarks" / "runtime" / "gateway_broker.py"
SPEC = importlib.util.spec_from_file_location("benchmark_gateway_broker", BROKER_PATH)
assert SPEC is not None and SPEC.loader is not None
BROKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BROKER)

def test_broker_uses_descriptive_cloudflare_compatible_user_agent():
    assert BROKER.USER_AGENT == "HOSSEINI-GitHub-AI-Engine-Benchmark/1.0"
    assert "Python-urllib" not in BROKER.USER_AGENT

def test_normalizes_openhands_model_alias_and_caps_output_tokens():
    body = BROKER.normalize_payload({
        "model": f"openai/{BROKER.MODEL}",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 2048,
    })
    assert body["model"] == BROKER.MODEL
    assert body["max_tokens"] == 512
    assert body["temperature"] == 0.0
    assert body["top_p"] == 1.0
    assert body["store"] is False
    assert body["stream"] is False
    assert "max_completion_tokens" not in body

def test_rejects_non_allowlisted_model():
    with pytest.raises(ValueError, match="allowlisted"):
        BROKER.normalize_payload({"model": "other-model", "messages": [{"role": "user", "content": "x"}]})

def test_rejects_empty_messages():
    with pytest.raises(ValueError, match="messages"):
        BROKER.normalize_payload({"model": BROKER.MODEL, "messages": []})

def test_rejects_boolean_token_limit():
    with pytest.raises(ValueError, match="positive integer"):
        BROKER.normalize_payload({"model": BROKER.MODEL, "messages": [{"role": "user", "content": "x"}], "max_tokens": True})

def test_gateway_origin_is_exact_https_worker():
    assert BROKER.validate_origin("https://hosseini-runtime-gateway.rezahosseini1373-1.workers.dev/") == \
        "https://hosseini-runtime-gateway.rezahosseini1373-1.workers.dev"
    with pytest.raises(ValueError):
        BROKER.validate_origin("https://example.com")

def test_extracts_usage_from_non_stream_response():
    payload = b'{"usage":{"prompt_tokens":12,"completion_tokens":9,"total_tokens":21},"choices":[{"finish_reason":"stop"}]}'
    usage = BROKER.extract_usage("application/json", payload)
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
    usage = BROKER.extract_usage("text/event-stream", payload)
    assert usage["prompt_tokens"] == 4
    assert usage["completion_tokens"] == 6
    assert usage["finish_reason"] == "stop"


def test_rejects_server_side_web_search():
    with pytest.raises(ValueError, match="web search"):
        BROKER.normalize_payload({
            "model": BROKER.MODEL,
            "messages": [{"role": "user", "content": "search the web"}],
            "web_search_options": {},
        })

def test_rejects_multimodal_message_content():
    with pytest.raises(ValueError, match="text message content"):
        BROKER.normalize_payload({
            "model": BROKER.MODEL,
            "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://example.com/image.png"}}]}],
        })

def test_rejects_non_function_tool_types():
    with pytest.raises(ValueError, match="function tools"):
        BROKER.normalize_payload({
            "model": BROKER.MODEL,
            "messages": [{"role": "user", "content": "use a tool"}],
            "tools": [{"type": "web_search", "web_search": {}}],
        })

def test_allows_text_content_parts_and_normalizes_null_limits():
    body = BROKER.normalize_payload({
        "model": BROKER.MODEL,
        "messages": [{"role": "user", "content": [{"type": "text", "text": "hello"}]}],
        "max_completion_tokens": None,
        "stream": None,
    })
    assert body["messages"][0]["content"] == "hello"
    assert body["max_tokens"] == 512
    assert body["stream"] is False
