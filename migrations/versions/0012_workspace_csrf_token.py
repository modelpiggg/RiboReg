"""Persist one synchronizer token per workspace for multi-tab consistency."""
import hashlib
import secrets

from alembic import op
import sqlalchemy as sa

revision = "0012_workspace_csrf_token"
down_revision = "0011_guest_workspaces"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {item["name"]: item for item in sa.inspect(bind).get_columns("workspaces")}
    if "csrf_token" not in columns:
        # Keep this nullable at the database layer: SQLite would rebuild the
        # referenced workspaces parent to apply NOT NULL and ON DELETE CASCADE
        # would delete its owned records. Application creation/authentication
        # enforces a populated token instead.
        op.add_column("workspaces", sa.Column("csrf_token", sa.String(64), nullable=True))
    rows = bind.execute(sa.text("SELECT workspace_id, csrf_token FROM workspaces")).all()
    for workspace_id, current in rows:
        if not current:
            token = secrets.token_urlsafe(32)
            bind.execute(sa.text("UPDATE workspaces SET csrf_token=:token, csrf_hash=:hash WHERE workspace_id=:id"),
                         {"token": token, "hash": hashlib.sha256(token.encode()).hexdigest(), "id": workspace_id})
        else:
            expected_hash = hashlib.sha256(current.encode()).hexdigest()
            bind.execute(sa.text("UPDATE workspaces SET csrf_hash=:hash WHERE workspace_id=:id AND csrf_hash<>:hash"),
                         {"hash": expected_hash, "id": workspace_id})


def downgrade():
    raise RuntimeError("Workspace CSRF token migration is forward-only; restore a verified pre-migration SQLite backup to roll back.")
