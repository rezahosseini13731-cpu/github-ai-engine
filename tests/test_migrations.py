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
    assert {"users", "project_memberships", "audit_events", "revoked_tokens"}.issubset(tables)
    agent_run_columns = {column["name"] for column in inspect(engine).get_columns("agent_runs")}
    assert "handoff_sha256" in agent_run_columns
    assert "task_plans" in tables
    plan_columns = {column["name"] for column in inspect(engine).get_columns("task_plans")}
    assert {
        "plan_json", "plan_sha256", "approval_id", "revision",
        "planner_provider", "planner_model", "planner_input_tokens",
        "planner_output_tokens", "planner_cost_usd",
    }.issubset(plan_columns)
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, last_sequence, last_hash FROM audit_chain_head WHERE id = 1")
        ).one()
    assert row.last_sequence == 0
    assert row.last_hash == "0" * 64
