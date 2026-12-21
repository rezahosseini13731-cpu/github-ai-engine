from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
import pytest
from sqlalchemy.orm import Session

from app.db.models import Base, Project, ProjectMembership, User


def test_database_schema_creates_expected_tables() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    tables = set(inspect(engine).get_table_names())
    assert {
        "users", "projects", "project_memberships", "tasks",
        "approval_records", "audit_chain_head", "audit_events", "agent_runs",
        "revoked_tokens",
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


def test_database_allows_only_one_platform_owner() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            User(id="owner-1", username="owner1", password_hash="hash", is_platform_owner=True),
            User(id="owner-2", username="owner2", password_hash="hash", is_platform_owner=True),
        ])
        with pytest.raises(IntegrityError):
            session.commit()
