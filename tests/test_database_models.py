from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from app.db.models import (
    ApprovalRecord, AuditChainHead, AuditEventRecord, Base, Project,
    ProjectMembership, Task, User, AgentRun,
)


def test_database_schema_creates_expected_tables() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    tables = set(inspect(engine).get_table_names())
    assert {
        "users", "projects", "project_memberships", "tasks",
        "approval_records", "audit_chain_head", "audit_events", "agent_runs",
    }.issubset(tables)


def test_project_membership_is_unique_per_user_and_project() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id="u1", username="owner", password_hash="hash"))
        session.add(Project(id="p1", name="Demo", repository_full_name="org/demo"))
        session.commit()
        session.add(ProjectMembership(user_id="u1", project_id="p1", role="owner"))
        session.commit()
        session.add(ProjectMembership(user_id="u1", project_id="p1", role="developer"))
        try:
            session.commit()
            assert False, "duplicate membership should be rejected"
        except Exception:
            session.rollback()
