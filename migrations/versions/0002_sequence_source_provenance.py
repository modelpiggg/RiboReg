"""Attach the recorded source to each immutable sequence version."""
from alembic import op
from sqlalchemy import Column, String, inspect

revision = "0002_sequence_source"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("sequence_versions")}
    if "source_id" not in columns:
        with op.batch_alter_table("sequence_versions") as batch:
            batch.add_column(Column("source_id", String(36), nullable=True))
            batch.create_foreign_key("fk_sequence_versions_source_id", "data_source_records", ["source_id"], ["source_id"], ondelete="SET NULL")

def downgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("sequence_versions")}
    if "source_id" in columns:
        with op.batch_alter_table("sequence_versions") as batch:
            batch.drop_constraint("fk_sequence_versions_source_id", type_="foreignkey")
            batch.drop_column("source_id")
