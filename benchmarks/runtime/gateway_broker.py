"""Narrow Unix-socket broker for isolated coding-agent benchmark jobs."""
from __future__ import annotations
import argparse, json, os, socket, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "@cf/zai-org/glm-4.7-flash"
MODEL_ALIASES = {MODEL, f"openai/{MODEL}"}
DUMMY_AUTH = "Bearer benchmark-placeholder"
USER_AGENT = "HOSSEINI-GitHub-AI-Engine-Benchmark/1.0"
MAX_REQUEST_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_OUTPUT_TOKENS = 512
METRICS_LOCK = threading.Lock()

def validate_origin(origin: str) -> str:
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or parsed.hostname != "hosseini-runtime-gateway.rezahosseini1373-1.workers.dev"
        or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("RUNTIME_GATEWAY_ORIGIN is not the approved HTTPS gateway")
    return origin.rstrip("/")

def normalize_payload(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("JSON object required")
    if value.get("model") not in MODEL_ALIASES:
        raise ValueError("model is not allowlisted")
    if "web_search_options" in value or "audio" in value:
        raise ValueError("server-side web search and audio are disabled")
    modalities = value.get("modalities")
    if modalities is not None and modalities != ["text"]:
        raise ValueError("only text output is allowed")

    messages = value.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) > 100:
        raise ValueError("messages must be a non-empty bounded array")
    normalized_messages = []
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("each message must be an object")
        item = dict(message)
        content = item.get("content")
        if isinstance(content, list):
            text_parts = []
            for part in content:
                if not isinstance(part, dict) or part.get("type") != "text" or not isinstance(part.get("text"), str):
                    raise ValueError("only text message content is allowed")
                text_parts.append(part["text"])
            item["content"] = "".join(text_parts)
        elif content is not None and not isinstance(content, str):
            raise ValueError("message content must be text or null")
        normalized_messages.append(item)

    tools = value.get("tools")
    if tools is not None:
        if not isinstance(tools, list) or len(tools) > 32:
            raise ValueError("tools must be a bounded function array")
        for tool in tools:
            if (not isinstance(tool, dict) or tool.get("type") != "function"
                or not isinstance(tool.get("function"), dict)
                or not isinstance(tool["function"].get("name"), str)):
                raise ValueError("only function tools are allowed")

    requested = value.get("max_tokens")
    if requested is None:
        requested = value.get("max_completion_tokens")
    if requested is None:
        requested = MAX_OUTPUT_TOKENS
    if type(requested) is not int or requested < 1:
        raise ValueError("max_tokens must be a positive integer")
    if value.get("stream") is not None and type(value["stream"]) is not bool:
        raise ValueError("stream must be boolean")

    body = dict(value)
    body["model"] = MODEL
    body["messages"] = normalized_messages
    body["max_tokens"] = min(requested, MAX_OUTPUT_TOKENS)
    body["temperature"] = 0.0
    body["top_p"] = 1.0
    body["store"] = False
    if value.get("stream") is None:
        body["stream"] = False
    body.pop("max_completion_tokens", None)
    return body

def extract_usage(content_type: str, payload: bytes) -> dict:
    usage, finish_reason = {}, None
    if "text/event-stream" in content_type:
        candidates = []
        for line in payload.splitlines():
            if line.startswith(b"data:"):
                data = line[5:].strip()
                if data and data != b"[DONE]":
                    candidates.append(data)
    else:
        candidates = [payload]
    for candidate in candidates:
        try:
            item = json.loads(candidate)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(item, dict):
            if isinstance(item.get("usage"), dict):
                usage = item["usage"]
            choices = item.get("choices")
            if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                finish_reason = choices[0].get("finish_reason", finish_reason)
    return {
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "neurons": usage.get("neurons"),
        "finish_reason": finish_reason,
    }

def append_metric(path: str, record: dict) -> None:
    if not path:
        return
    line = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
    with METRICS_LOCK:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line)

def make_handler(origin: str, run_token: str, metrics_path: str):
    opener = build_opener(ProxyHandler({}))
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "BenchmarkBroker"
        sys_version = ""
        def log_message(self, _format, *_args):
            return
        def respond(self, status: int, body: bytes, content_type: str = "application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            self.close_connection = True
        def do_GET(self):
            if self.path == "/health":
                self.respond(200, b'{"status":"ok","broker":"local-only"}')
            else:
                self.respond(404, b'{"error":"not_found"}')
        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.respond(404, b'{"error":"not_found"}')
                return
            if self.headers.get("Authorization", "") != DUMMY_AUTH:
                self.respond(401, b'{"error":"invalid_local_credential"}')
                return
            if self.headers.get("Transfer-Encoding"):
                self.respond(400, b'{"error":"transfer_encoding_not_supported"}')
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.respond(400, b'{"error":"invalid_content_length"}')
                return
            if length < 1 or length > MAX_REQUEST_BYTES:
                self.respond(413, b'{"error":"request_too_large"}')
                return
            raw = self.rfile.read(length)
            if len(raw) != length:
                self.respond(400, b'{"error":"incomplete_request_body"}')
                return
            try:
                body = normalize_payload(json.loads(raw))
            except (json.JSONDecodeError, ValueError) as exc:
                message = str(exc).replace('"', "'")[:120]
                self.respond(400, json.dumps({"error": message}).encode())
                return
            started = time.monotonic()
            upstream_request = Request(
                origin + "/v1/chat/completions",
                data=json.dumps(body, separators=(",", ":")).encode(),
                headers={"Authorization": f"Bearer {run_token}", "Content-Type": "application/json",
                         "Accept": "text/event-stream, application/json", "User-Agent": USER_AGENT},
                method="POST",
            )
            status, response_body, response_type = 502, b'{"error":"upstream_unavailable"}', "application/json"
            try:
                try:
                    upstream = opener.open(upstream_request, timeout=90)
                except HTTPError as exc:
                    upstream = exc
                status = int(getattr(upstream, "status", getattr(upstream, "code", 200)))
                response_type = upstream.headers.get("Content-Type", "application/json")
                response_body = upstream.read(MAX_RESPONSE_BYTES + 1)
                if len(response_body) > MAX_RESPONSE_BYTES:
                    status, response_type = 502, "application/json"
                    response_body = b'{"error":"upstream_response_too_large"}'
            except (URLError, TimeoutError, OSError):
                status, response_type = 502, "application/json"
                response_body = b'{"error":"upstream_unavailable_or_timed_out"}'
            append_metric(metrics_path, {
                "status": status, "model": MODEL, "request_bytes": len(raw),
                "response_bytes": len(response_body), "stream": bool(body.get("stream", False)),
                "latency_ms": round((time.monotonic() - started) * 1000, 2),
                **extract_usage(response_type, response_body),
            })
            self.respond(status, response_body, response_type)
        def do_HEAD(self):
            self.respond(404, b'{"error":"not_found"}')
        def do_PUT(self):
            self.respond(405, b'{"error":"method_not_allowed"}')
        def do_DELETE(self):
            self.respond(405, b'{"error":"method_not_allowed"}')
    return Handler

class ThreadingUnixHTTPServer(ThreadingMixIn, HTTPServer):
    address_family = socket.AF_UNIX
    daemon_threads = True
    allow_reuse_address = True
    def server_bind(self):
        self.socket.bind(self.server_address)
        os.chmod(self.server_address, 0o666)
        self.server_name, self.server_port = "localhost", 0

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", required=True)
    args = parser.parse_args()
    origin = validate_origin(os.environ["RUNTIME_GATEWAY_ORIGIN"])
    run_token = os.environ["RUN_TOKEN"]
    metrics_path = os.environ["METRICS_PATH"]
    if not run_token or len(run_token) > 4096:
        raise SystemExit("A bounded run-scoped token is required")
    try:
        os.unlink(args.socket)
    except FileNotFoundError:
        pass
    server = ThreadingUnixHTTPServer(args.socket, make_handler(origin, run_token, metrics_path))
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        try:
            os.unlink(args.socket)
        except FileNotFoundError:
            pass

if __name__ == "__main__":
    main()
