"""Add isolated anonymous workspaces and quarantine pre-existing private rows."""
from datetime import datetime, timedelta
import hashlib
import secrets

from alembic import op
import sqlalchemy as sa

revision = "0011_guest_workspaces"
down_revision = "0010_reference_motifs"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "workspaces" not in inspector.get_table_names():
        op.create_table(
            "workspaces",
            sa.Column("workspace_id", sa.String(36), primary_key=True),
            sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
            sa.Column("csrf_hash", sa.String(64), nullable=False),
            sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        )
    workspace_indexes = {item["name"] for item in sa.inspect(bind).get_indexes("workspaces")}
    if "ix_workspaces_last_seen_at" not in workspace_indexes:
        op.create_index("ix_workspaces_last_seen_at", "workspaces", ["last_seen_at"])
    if "ix_workspaces_expires_at" not in workspace_indexes:
        op.create_index("ix_workspaces_expires_at", "workspaces", ["expires_at"])
    # Preflight all tables before changing any of them. SQLite cannot add a
    # foreign key to an already existing column without rebuilding the table;
    # rebuilding these referenced parents with foreign_keys=ON can cascade
    # delete samples, sequences, task results, and other dependent records.
    ownership_tables = ("projects", "analysis_tasks", "artifacts")
    ownership_state = {}
    inspector = sa.inspect(bind)
    for table in ownership_tables:
        columns = {item["name"] for item in inspector.get_columns(table)}
        fks = inspector.get_foreign_keys(table)
        workspace_fk = next((item for item in fks
                             if item.get("referred_table") == "workspaces"
                             and item.get("constrained_columns") == ["workspace_id"]), None)
        if "workspace_id" in columns and workspace_fk is None:
            raise RuntimeError(
                f"Cannot safely add the workspace foreign key to {table}.workspace_id in place; "
                "a reviewed SQLite table rebuild is required. No ownership table was altered."
            )
        if workspace_fk and workspace_fk.get("options", {}).get("ondelete", "").upper() != "CASCADE":
            raise RuntimeError(
                f"Unexpected delete action on {table}.workspace_id foreign key; refusing an unsafe migration."
            )
        ownership_state[table] = (columns, workspace_fk)

    for table in ownership_tables:
        columns, workspace_fk = ownership_state[table]
        if "workspace_id" not in columns:
            # Native SQLite ADD COLUMN preserves existing rows and dependent
            # tables; a nullable REFERENCES column is valid with FK enforcement
            # enabled and no non-NULL default.
            bind.exec_driver_sql(
                f'ALTER TABLE "{table}" ADD COLUMN workspace_id VARCHAR(36) '
                'REFERENCES workspaces(workspace_id) ON DELETE CASCADE'
            )
    inspector = sa.inspect(bind)
    for table, index in (("projects", "ix_projects_workspace_id"),
                         ("analysis_tasks", "ix_analysis_tasks_workspace_id"),
                         ("artifacts", "ix_artifacts_workspace_id")):
        if index not in {item["name"] for item in inspector.get_indexes(table)}:
            op.create_index(index, table, ["workspace_id"])

    # All pre-Stage-6 private records are assigned to an inaccessible legacy owner.
    # This preserves user data without exposing it to newly issued visitor cookies.
    now = datetime.utcnow()
    legacy_id = "00000000-0000-4000-8000-000000000001"
    if not bind.execute(sa.text("SELECT 1 FROM workspaces WHERE workspace_id=:id"), {"id": legacy_id}).first():
        csrf = secrets.token_urlsafe(32)
        columns = {item["name"] for item in sa.inspect(bind).get_columns("workspaces")}
        names = ["workspace_id", "token_hash", "csrf_hash", "is_legacy", "created_at", "last_seen_at", "expires_at"]
        values = {"workspace_id": legacy_id, "token_hash": hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
                  "csrf_hash": hashlib.sha256(csrf.encode()).hexdigest(), "is_legacy": True,
                  "created_at": now, "last_seen_at": now, "expires_at": now + timedelta(days=36500)}
        if "csrf_token" in columns:
            names.insert(3, "csrf_token"); values["csrf_token"] = csrf
        bind.execute(sa.text("INSERT INTO workspaces(" + ",".join(names) + ") VALUES (" +
                             ",".join(":" + name for name in names) + ")"), values)
    for table in ("projects", "analysis_tasks", "artifacts"):
        op.get_bind().execute(sa.text(f"UPDATE {table} SET workspace_id=:workspace WHERE workspace_id IS NULL"),
                              {"workspace": legacy_id})


def downgrade():
    raise RuntimeError("Guest workspace ownership is forward-only. Restore a verified pre-migration SQLite backup to roll back.")
