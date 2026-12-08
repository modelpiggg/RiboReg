"""Persist an explicit chain/alignment choice for structure mapping tasks."""
from alembic import op
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, JSON, String, inspect

revision = "0004_structure_mapping_selection"
down_revision = "0003_task_retry_link"
branch_labels = None
depends_on = None


def upgrade():
    if "structure_mapping_selections" in inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "structure_mapping_selections",
        Column("task_id", String(36), ForeignKey("analysis_tasks.task_id", ondelete="CASCADE"), primary_key=True),
        Column("candidate_key", String(64), nullable=False),
        Column("confirmed_approximate", Boolean(), nullable=False, server_default="0"),
        Column("selection_json", JSON(), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )


def downgrade():
    if "structure_mapping_selections" in inspect(op.get_bind()).get_table_names():
        op.drop_table("structure_mapping_selections")
