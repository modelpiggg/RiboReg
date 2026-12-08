"""Persist a concise owner-visible task failure reason."""
from alembic import op
import sqlalchemy as sa

revision = "0013_task_error_message"
down_revision = "0012_workspace_csrf_token"
branch_labels = None
depends_on = None


def upgrade():
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("analysis_tasks")}
    if "error_message" not in columns:
        # SQLite can add this nullable column in place; avoid rebuilding the
        # workspace-referenced task table and triggering foreign-key actions.
        op.add_column("analysis_tasks", sa.Column("error_message", sa.Text(), nullable=True))


def downgrade():
    raise RuntimeError("Task failure details migration is forward-only; restore a verified backup to roll back.")
