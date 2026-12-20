from dataclasses import replace

from app.security.audit import AuditChain


def test_audit_chain_verifies_and_detects_tampering() -> None:
    chain = AuditChain()
    chain.append(actor_id="owner-1", project_id="p1", action="approve", outcome="success")
    chain.append(actor_id="agent-1", project_id="p1", action="create_pr", outcome="success")
    assert AuditChain.verify(chain.events)
    tampered = (chain.events[0], replace(chain.events[1], outcome="failure"))
    assert not AuditChain.verify(tampered)


def test_audit_details_are_snapshotted() -> None:
    details = {"files": ["src/main.py"]}
    chain = AuditChain()
    event = chain.append(
        actor_id="agent-1", project_id="p1", action="write", outcome="success",
        details=details,
    )
    details["files"].append("secret.txt")
    assert "secret.txt" not in event.details_json
    assert AuditChain.verify(chain.events)
