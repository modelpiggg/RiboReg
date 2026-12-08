"""Allow one ENCODE experiment accession to reference multiple data files."""
from alembic import op
import sqlalchemy as sa

revision = "0009_experiment_dataset_key"
down_revision = "0008_dataset_storage_key"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    table = sa.inspect(bind)
    uniques = table.get_unique_constraints("evidence_experiments")
    if any(item.get("column_names") == ["accession", "dataset_id"] for item in uniques):
        return
    # SQLite cannot drop its anonymous single-column UNIQUE constraint in place.
    op.create_table(
        "evidence_experiments_new",
        sa.Column("experiment_id", sa.String(36), primary_key=True),
        sa.Column("accession", sa.String(128), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), nullable=False),
        sa.Column("rbp_id", sa.String(36), sa.ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assay", sa.String(64), nullable=False), sa.Column("species", sa.String(128), nullable=False),
        sa.Column("cell_type", sa.String(200)), sa.Column("conditions", sa.Text()),
        sa.Column("replicate_info", sa.JSON(), nullable=False), sa.Column("source_url", sa.Text(), nullable=False),
        sa.UniqueConstraint("accession", "dataset_id", name="uq_experiment_accession_dataset"),
    )
    op.execute(sa.text("""INSERT INTO evidence_experiments_new
        (experiment_id, accession, dataset_id, rbp_id, assay, species, cell_type, conditions, replicate_info, source_url)
        SELECT experiment_id, accession, dataset_id, rbp_id, assay, species, cell_type, conditions, replicate_info, source_url
        FROM evidence_experiments"""))
    op.drop_table("evidence_experiments")
    op.rename_table("evidence_experiments_new", "evidence_experiments")
    for col in ("dataset_id", "rbp_id", "assay", "species", "cell_type"):
        op.create_index(f"ix_evidence_experiments_{col}", "evidence_experiments", [col])


def downgrade():
    bind = op.get_bind()
    duplicates = bind.execute(sa.text("SELECT accession FROM evidence_experiments GROUP BY accession HAVING COUNT(*) > 1 LIMIT 1")).first()
    if duplicates:
        raise RuntimeError("Cannot restore unique experiment accession while an accession has multiple data files.")
    op.create_table(
        "evidence_experiments_old",
        sa.Column("experiment_id", sa.String(36), primary_key=True), sa.Column("accession", sa.String(128), nullable=False, unique=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), nullable=False),
        sa.Column("rbp_id", sa.String(36), sa.ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assay", sa.String(64), nullable=False), sa.Column("species", sa.String(128), nullable=False),
        sa.Column("cell_type", sa.String(200)), sa.Column("conditions", sa.Text()),
        sa.Column("replicate_info", sa.JSON(), nullable=False), sa.Column("source_url", sa.Text(), nullable=False),
    )
    op.execute(sa.text("""INSERT INTO evidence_experiments_old
        (experiment_id, accession, dataset_id, rbp_id, assay, species, cell_type, conditions, replicate_info, source_url)
        SELECT experiment_id, accession, dataset_id, rbp_id, assay, species, cell_type, conditions, replicate_info, source_url
        FROM evidence_experiments"""))
    for col in ("dataset_id", "rbp_id", "assay", "species", "cell_type"):
        op.drop_index(f"ix_evidence_experiments_{col}", table_name="evidence_experiments")
    op.drop_table("evidence_experiments")
    op.rename_table("evidence_experiments_old", "evidence_experiments")
    for col in ("dataset_id", "rbp_id", "assay", "species", "cell_type"):
        op.create_index(f"ix_evidence_experiments_{col}", "evidence_experiments", [col])
