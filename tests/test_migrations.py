from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_initial_migration_builds_schema_and_audit_genesis(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / "migration-test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_path}")
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)

    engine = create_engine(f"sqlite:///{database_path}")
    tables = set(inspect(engine).get_table_names())
    assert "users" in tables
    assert "project_memberships" in tables
    assert "audit_events" in tables
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, last_sequence, last_hash FROM audit_chain_head WHERE id = 1")
        ).one()
    assert row.last_sequence == 0
    assert row.last_hash == "0" * 64
