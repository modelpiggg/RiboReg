"""Reference the locally stored source file without exposing its path publicly."""
from alembic import op
import sqlalchemy as sa

revision = "0008_dataset_storage_key"
down_revision = "0007_dataset_downloaded_at"
branch_labels = None
depends_on = None


def upgrade():
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("evidence_datasets")}
    if "storage_key" not in columns:
        op.add_column("evidence_datasets", sa.Column("storage_key", sa.Text(), nullable=True))


def downgrade():
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("evidence_datasets")}
    if "storage_key" in columns:
        op.drop_column("evidence_datasets", "storage_key")
