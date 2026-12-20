from datetime import datetime, timezone
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditChainHead, AuditEventRecord


_GENESIS = "0" * 64


def _hash(fields: dict) -> str:
    encoded = json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _transaction(session: Session):
    return session.begin_nested() if session.in_transaction() else session.begin()


def append_audit_event(
    session: Session, *, actor_id: str, project_id: str | None,
    action: str, outcome: str, details: dict | None = None,
) -> AuditEventRecord:
    if not actor_id or not action or not outcome:
        raise ValueError("Audit actor, action, and outcome are required")

    with _transaction(session):
        head = session.scalar(
            select(AuditChainHead).where(AuditChainHead.id == 1).with_for_update()
        )
        if head is None:
            raise RuntimeError("Audit chain head is missing; apply database migrations")

        occurred_at = datetime.now(timezone.utc)
        details_json = json.dumps(
            details or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        sequence = head.last_sequence + 1
        fields = {
            "sequence": sequence,
            "occurred_at": occurred_at.isoformat(),
            "actor_id": actor_id,
            "project_id": project_id,
            "action": action,
            "outcome": outcome,
            "details_json": details_json,
            "previous_hash": head.last_hash or _GENESIS,
        }
        event_hash = _hash(fields)
        record_fields = dict(fields)
        record_fields["occurred_at"] = occurred_at
        record = AuditEventRecord(**record_fields, event_hash=event_hash)
        session.add(record)
        head.last_sequence = sequence
        head.last_hash = event_hash
        session.flush()
        return record


def verify_audit_chain(session: Session) -> bool:
    events = session.scalars(
        select(AuditEventRecord).order_by(AuditEventRecord.sequence.asc())
    ).all()
    previous_hash = _GENESIS
    expected_sequence = 1
    for event in events:
        occurred_at = event.occurred_at
        if occurred_at.tzinfo is None:
            occurred_at = occurred_at.replace(tzinfo=timezone.utc)
        fields = {
            "sequence": event.sequence,
            "occurred_at": occurred_at.isoformat(),
            "actor_id": event.actor_id,
            "project_id": event.project_id,
            "action": event.action,
            "outcome": event.outcome,
            "details_json": event.details_json,
            "previous_hash": event.previous_hash,
        }
        if event.sequence != expected_sequence or event.previous_hash != previous_hash:
            return False
        if _hash(fields) != event.event_hash:
            return False
        previous_hash = event.event_hash
        expected_sequence += 1

    head = session.get(AuditChainHead, 1)
    if head is None:
        return False
    return head.last_sequence == expected_sequence - 1 and head.last_hash == previous_hash
