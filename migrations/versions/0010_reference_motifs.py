"""Store source-traceable reference motifs separately from experimental evidence."""
from alembic import op
import sqlalchemy as sa

revision = "0010_reference_motifs"
down_revision = "0009_experiment_dataset_key"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "reference_motifs" not in inspector.get_table_names():
        op.create_table(
            "reference_motifs",
            sa.Column("motif_id", sa.String(128), primary_key=True),
            sa.Column("motif_name", sa.String(200), nullable=False),
            sa.Column("tf_id", sa.String(128), nullable=False),
            sa.Column("rbp_name", sa.String(200), nullable=False),
            sa.Column("species", sa.String(128), nullable=False),
            sa.Column("source_database", sa.String(128), nullable=False),
            sa.Column("source_version", sa.String(64), nullable=False),
            sa.Column("source_url", sa.Text(), nullable=False),
            sa.Column("record_url", sa.Text(), nullable=False),
            sa.Column("study", sa.String(256), nullable=False),
            sa.Column("evidence_type", sa.String(32), nullable=False),
            sa.Column("matrix", sa.JSON(), nullable=False),
            sa.Column("matrix_type", sa.String(64), nullable=False),
            sa.Column("base_order", sa.JSON(), nullable=False),
            sa.Column("sequence_length", sa.Integer(), nullable=False),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        )
        inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("reference_motifs")}
    if "ix_reference_motifs_rbp_species" not in indexes:
        op.create_index("ix_reference_motifs_rbp_species", "reference_motifs", ["rbp_name", "species"])


def downgrade():
    inspector = sa.inspect(op.get_bind())
    if "reference_motifs" not in inspector.get_table_names():
        return
    if "ix_reference_motifs_rbp_species" in {item["name"] for item in inspector.get_indexes("reference_motifs")}:
        op.drop_index("ix_reference_motifs_rbp_species", table_name="reference_motifs")
    op.drop_table("reference_motifs")
