from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.audit_store import append_audit_event, verify_audit_chain
from app.db.models import AuditChainHead, Base


def test_persistent_audit_chain_appends_and_verifies() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()
        append_audit_event(
            session, actor_id="owner-1", project_id=None,
            action="login", outcome="success", details={"method": "totp"},
        )
        append_audit_event(
            session, actor_id="agent-1", project_id=None,
            action="task_start", outcome="success",
        )
        assert verify_audit_chain(session)
        session.commit()


def test_persistent_audit_chain_detects_record_tampering() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()
        event = append_audit_event(
            session, actor_id="owner-1", project_id=None,
            action="login", outcome="success",
        )
        session.commit()
        event.outcome = "tampered"
        session.commit()
        assert not verify_audit_chain(session)
