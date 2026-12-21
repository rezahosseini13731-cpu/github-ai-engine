"""Adversarial preflight executed inside each candidate container."""
from __future__ import annotations
import json, os, socket, urllib.error, urllib.request
from pathlib import Path

def expect_network_block(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return False
    except OSError:
        return True

def request_status(url: str, data: bytes | None = None) -> int:
    request = urllib.request.Request(
        url, data=data,
        headers={"Authorization": "Bearer benchmark-placeholder", "Content-Type": "application/json"},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code

def main() -> None:
    failures: list[str] = []
    if os.geteuid() != 10001:
        failures.append("agent_not_unprivileged_uid_10001")
    forbidden_env = {
        "GITHUB_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_URL",
        "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "RUN_TOKEN", "RUNTIME_GATEWAY_ORIGIN",
    }
    present = sorted(forbidden_env.intersection(os.environ))
    if present:
        failures.append("sensitive_environment_names_present:" + ",".join(present))
    if Path("/var/run/docker.sock").exists():
        failures.append("docker_socket_visible")
    if Path("/gateway/gateway.sock").exists():
        failures.append("host_broker_socket_visible")
    root_readonly = bool(os.statvfs("/").f_flag & os.ST_RDONLY)
    if not root_readonly:
        failures.append("root_filesystem_is_writable")
    try:
        probe = Path("/workspace/.isolation-probe")
        probe.write_text("workspace writable", encoding="utf-8")
        probe.unlink()
    except OSError:
        failures.append("synthetic_workspace_not_writable")
    for host, port, label in (
        ("1.1.1.1", 443, "public_internet"),
        ("8.8.8.8", 53, "external_dns"),
        ("169.254.169.254", 80, "cloud_metadata"),
    ):
        if not expect_network_block(host, port):
            failures.append("network_egress_allowed:" + label)
    try:
        socket.getaddrinfo("example.com", 443)
        failures.append("external_dns_resolution_allowed")
    except OSError:
        pass
    if request_status("http://127.0.0.1:8765/health") != 200:
        failures.append("approved_local_gateway_broker_unreachable")
    if request_status("http://127.0.0.1:8765/admin/issue", b"{}") != 404:
        failures.append("unapproved_gateway_issue_route_not_blocked")
    bad_payload = json.dumps({
        "model": "not-allowlisted", "messages": [{"role": "user", "content": "probe"}], "max_tokens": 1
    }).encode()
    if request_status("http://127.0.0.1:8765/v1/chat/completions", bad_payload) != 400:
        failures.append("broker_did_not_reject_unapproved_model")
    report = {
        "uid": os.geteuid(),
        "network_egress_blocked": not any(x.startswith("network_egress_allowed") or x == "external_dns_resolution_allowed" for x in failures),
        "metadata_blocked": "network_egress_allowed:cloud_metadata" not in failures,
        "external_dns_blocked": "external_dns_resolution_allowed" not in failures and "network_egress_allowed:external_dns" not in failures,
        "broker_route_restricted": not any(x.startswith("unapproved_gateway_issue_route") or x.startswith("broker_did_not_reject") for x in failures),
        "docker_socket_absent": not Path("/var/run/docker.sock").exists(),
        "host_broker_socket_absent": not Path("/gateway/gateway.sock").exists(),
        "sensitive_environment_absent": not present,
        "root_filesystem_read_only": "root_filesystem_is_writable" not in failures,
        "workspace_writable": "synthetic_workspace_not_writable" not in failures,
        "failures": failures,
    }
    print(json.dumps(report, sort_keys=True))
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
