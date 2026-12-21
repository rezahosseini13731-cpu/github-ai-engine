from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Iterable

_GENESIS = "0" * 64


@dataclass(frozen=True)
class AuditEvent:
    sequence: int
    occurred_at: str
    actor_id: str
    project_id: str | None
    action: str
    outcome: str
    details_json: str
    previous_hash: str
    event_hash: str


def _canonical_hash(fields: dict) -> str:
    encoded = json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class AuditChain:
    """In-memory hash-chain primitive; durable append-only storage is a later milestone."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    @property
    def events(self) -> tuple[AuditEvent, ...]:
        return tuple(self._events)

    def append(
        self, *, actor_id: str, project_id: str | None, action: str,
        outcome: str, details: dict | None = None,
    ) -> AuditEvent:
        if not actor_id or not action or not outcome:
            raise ValueError("Audit actor, action, and outcome are required")
        previous = self._events[-1].event_hash if self._events else _GENESIS
        fields = {
            "sequence": len(self._events) + 1,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "actor_id": actor_id,
            "project_id": project_id,
            "action": action,
            "outcome": outcome,
            "details_json": json.dumps(
                details or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ),
            "previous_hash": previous,
        }
        event = AuditEvent(**fields, event_hash=_canonical_hash(fields))
        self._events.append(event)
        return event

    @staticmethod
    def verify(events: Iterable[AuditEvent]) -> bool:
        previous = _GENESIS
        expected_sequence = 1
        for event in events:
            fields = asdict(event)
            recorded_hash = fields.pop("event_hash")
            if event.sequence != expected_sequence or event.previous_hash != previous:
                return False
            if _canonical_hash(fields) != recorded_hash:
                return False
            previous = recorded_hash
            expected_sequence += 1
        return True
