"""Record when an external evidence file was fetched locally."""
from alembic import op
import sqlalchemy as sa

revision = "0007_dataset_downloaded_at"
down_revision = "0006_rbp_experimental_evidence"
branch_labels = None
depends_on = None


def upgrade():
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("evidence_datasets")}
    if "downloaded_at" not in columns:
        op.add_column("evidence_datasets", sa.Column("downloaded_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("evidence_datasets")}
    if "downloaded_at" in columns:
        op.drop_column("evidence_datasets", "downloaded_at")
