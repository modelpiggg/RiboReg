"""Link a manually retried task to its prior failed task."""
from alembic import op
from sqlalchemy import Column, ForeignKey, String, inspect

revision = "0003_task_retry_link"
down_revision = "0002_sequence_source"
branch_labels = None
depends_on = None

def upgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("analysis_tasks")}
    if "retry_of_task_id" not in columns:
        with op.batch_alter_table("analysis_tasks") as batch:
            batch.add_column(Column("retry_of_task_id", String(36), nullable=True))
            batch.create_foreign_key("fk_analysis_tasks_retry_of_task_id", "analysis_tasks", ["retry_of_task_id"], ["task_id"], ondelete="SET NULL")
            batch.create_index("ix_analysis_tasks_retry_of_task_id", ["retry_of_task_id"])

def downgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("analysis_tasks")}
    if "retry_of_task_id" in columns:
        with op.batch_alter_table("analysis_tasks") as batch:
            batch.drop_index("ix_analysis_tasks_retry_of_task_id")
            # The initial schema historically came from current ORM metadata,
            # where this self-reference could be reflected as unnamed. Dropping
            # the column removes either form of its associated foreign key.
            batch.drop_column("retry_of_task_id")
