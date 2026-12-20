from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.approval_store import (
    consume_approval_record, create_approval_record, decide_approval_record,
)
from app.db.models import AuditChainHead, Base, Project, ProjectMembership, User
from app.security.auth import hash_password


def setup_database():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            User(id="owner-1", username="owner", password_hash=hash_password("long-owner-password")),
            User(id="dev-1", username="developer", password_hash=hash_password("long-developer-password")),
            Project(id="p1", name="Demo", repository_full_name="org/demo"),
        ])
        session.flush()
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.add_all([
            ProjectMembership(user_id="owner-1", project_id="p1", role="owner"),
            ProjectMembership(user_id="dev-1", project_id="p1", role="developer"),
        ])
        session.commit()
    return engine, "p1"


def test_persistent_approval_requires_owner_and_exact_payload() -> None:
    engine, project_id = setup_database()
    with Session(engine) as session:
        record = create_approval_record(
            session, project_id=project_id, requested_by="agent-1",
            action="create_pull_request", payload={"branch": "task-1"},
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        with pytest.raises(PermissionError):
            decide_approval_record(
                session, approval_id=record.id, approver_id="dev-1", decision="approved"
            )
        approved = decide_approval_record(
            session, approval_id=record.id, approver_id="owner-1", decision="approved"
        )
        assert approved.status == "approved"
        consumed = consume_approval_record(
            session, approval_id=record.id, actor_id="agent-1",
            project_id=project_id, action="create_pull_request",
            payload={"branch": "task-1"},
        )
        assert consumed.status == "consumed"
        with pytest.raises(ValueError):
            consume_approval_record(
                session, approval_id=record.id, actor_id="agent-1",
                project_id=project_id, action="create_pull_request",
                payload={"branch": "task-2"},
            )


def test_persistent_approval_rejects_replay_on_wrong_action() -> None:
    engine, project_id = setup_database()
    with Session(engine) as session:
        record = create_approval_record(
            session, project_id=project_id, requested_by="agent-1",
            action="create_pull_request", payload={"branch": "task-1"},
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        decide_approval_record(
            session, approval_id=record.id, approver_id="owner-1", decision="approved"
        )
        with pytest.raises(ValueError, match="project or action"):
            consume_approval_record(
                session, approval_id=record.id, actor_id="agent-1",
                project_id=project_id, action="merge_pull_request",
                payload={"branch": "task-1"},
            )


def test_approval_cannot_be_consumed_by_another_actor() -> None:
    engine, project_id = setup_database()
    with Session(engine) as session:
        record = create_approval_record(
            session, project_id=project_id, requested_by="agent-1",
            action="create_pull_request", payload={"branch": "task-1"},
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        decide_approval_record(
            session, approval_id=record.id, approver_id="owner-1", decision="approved"
        )
        with pytest.raises(PermissionError):
            consume_approval_record(
                session, approval_id=record.id, actor_id="agent-2",
                project_id=project_id, action="create_pull_request",
                payload={"branch": "task-1"},
            )
