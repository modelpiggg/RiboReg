"""Persist public RBP experimental evidence with source provenance."""
from alembic import op
import sqlalchemy as sa

revision = "0006_rbp_experimental_evidence"
down_revision = "0005_mapping_user_confirmation"
branch_labels = None
depends_on = None


def upgrade():
    # The historical 0001 migration uses current Base.metadata.create_all(). On a
    # truly fresh checkout that creates present-day tables before this revision runs.
    # In that case all six tables already exist and no DDL is needed here.
    required = {"rbp_records", "evidence_datasets", "evidence_experiments",
                "evidence_references", "binding_evidence", "sample_evidence_links"}
    if required.issubset(set(sa.inspect(op.get_bind()).get_table_names())):
        return
    op.create_table(
        "rbp_records",
        sa.Column("rbp_id", sa.String(36), primary_key=True), sa.Column("name", sa.String(300), nullable=False),
        sa.Column("gene_symbol", sa.String(128)), sa.Column("gene_id", sa.String(128)),
        sa.Column("uniprot_id", sa.String(32)), sa.Column("species", sa.String(128), nullable=False),
        sa.Column("identifier_source", sa.Text()), sa.UniqueConstraint("gene_symbol", "species", name="uq_rbp_symbol_species"),
    )
    for col in ("gene_symbol", "gene_id", "uniprot_id", "species"):
        op.create_index(f"ix_rbp_records_{col}", "rbp_records", [col])
    op.create_table(
        "evidence_datasets", sa.Column("dataset_id", sa.String(36), primary_key=True),
        sa.Column("accession", sa.String(128), nullable=False, unique=True), sa.Column("name", sa.String(300), nullable=False),
        sa.Column("source", sa.String(128), nullable=False), sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("version", sa.String(128)), sa.Column("license_info", sa.Text()), sa.Column("species", sa.String(128)),
        sa.Column("genome_assembly", sa.String(64)), sa.Column("file_format", sa.String(64)),
        sa.Column("coordinate_system", sa.String(64)), sa.Column("source_checksum", sa.String(128)),
        sa.Column("sha256", sa.String(64)), sa.Column("original_filename", sa.String(255)),
        sa.Column("imported_at", sa.DateTime(timezone=True)), sa.Column("import_state", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("import_record_count", sa.Integer(), nullable=False, server_default="0"), sa.Column("import_error", sa.Text()),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
    )
    for col in ("source", "species", "genome_assembly", "import_state"):
        op.create_index(f"ix_evidence_datasets_{col}", "evidence_datasets", [col])
    op.create_table(
        "evidence_experiments", sa.Column("experiment_id", sa.String(36), primary_key=True),
        sa.Column("accession", sa.String(128), nullable=False, unique=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), nullable=False),
        sa.Column("rbp_id", sa.String(36), sa.ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assay", sa.String(64), nullable=False), sa.Column("species", sa.String(128), nullable=False),
        sa.Column("cell_type", sa.String(200)), sa.Column("conditions", sa.Text()),
        sa.Column("replicate_info", sa.JSON(), nullable=False, server_default="{}"), sa.Column("source_url", sa.Text(), nullable=False),
    )
    for col in ("dataset_id", "rbp_id", "assay", "species", "cell_type"):
        op.create_index(f"ix_evidence_experiments_{col}", "evidence_experiments", [col])
    op.create_table(
        "evidence_references", sa.Column("reference_id", sa.String(36), primary_key=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_record_id", sa.String(200), nullable=False), sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("raw_metadata", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_evidence_references_dataset_id", "evidence_references", ["dataset_id"])
    op.create_table(
        "binding_evidence", sa.Column("evidence_id", sa.String(36), primary_key=True),
        sa.Column("rbp_id", sa.String(36), sa.ForeignKey("rbp_records.rbp_id", ondelete="RESTRICT"), nullable=False),
        sa.Column("experiment_id", sa.String(36), sa.ForeignKey("evidence_experiments.experiment_id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("evidence_datasets.dataset_id", ondelete="CASCADE"), nullable=False),
        sa.Column("reference_id", sa.String(36), sa.ForeignKey("evidence_references.reference_id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False), sa.Column("gene_id", sa.String(128)),
        sa.Column("transcript_id", sa.String(128)), sa.Column("genome_assembly", sa.String(64)),
        sa.Column("chromosome", sa.String(64)), sa.Column("start", sa.Integer()), sa.Column("end", sa.Integer()),
        sa.Column("strand", sa.String(1)), sa.Column("coordinate_system", sa.String(64)),
        sa.Column("raw_score", sa.String(128)), sa.Column("score_type", sa.String(160)),
        sa.Column("source_record_id", sa.String(200), nullable=False), sa.Column("raw_fields", sa.JSON(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("dataset_id", "source_record_id", name="uq_evidence_dataset_record"),
    )
    for col in ("rbp_id", "experiment_id", "dataset_id", "reference_id", "gene_id", "transcript_id", "genome_assembly", "chromosome"):
        op.create_index(f"ix_binding_evidence_{col}", "binding_evidence", [col])
    op.create_index("ix_evidence_region", "binding_evidence", ["genome_assembly", "chromosome", "start", "end"])
    op.create_table(
        "sample_evidence_links", sa.Column("link_id", sa.String(36), primary_key=True),
        sa.Column("sample_id", sa.String(36), sa.ForeignKey("rna_samples.sample_id", ondelete="CASCADE"), nullable=False),
        sa.Column("species", sa.String(128), nullable=False), sa.Column("basis", sa.String(32), nullable=False),
        sa.Column("gene_id", sa.String(128)), sa.Column("transcript_id", sa.String(128)), sa.Column("assembly", sa.String(64)),
        sa.Column("chromosome", sa.String(64)), sa.Column("start", sa.Integer()), sa.Column("end", sa.Integer()),
        sa.Column("strand", sa.String(1)), sa.Column("coordinate_system", sa.String(64)),
        sa.Column("identifier_source", sa.Text(), nullable=False), sa.Column("uncertainty", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("sample_id", "species", "gene_id", "transcript_id", "assembly"):
        op.create_index(f"ix_sample_evidence_links_{col}", "sample_evidence_links", [col])


def downgrade():
    op.drop_table("sample_evidence_links")
    op.drop_table("binding_evidence")
    op.drop_table("evidence_references")
    op.drop_table("evidence_experiments")
    op.drop_table("evidence_datasets")
    op.drop_table("rbp_records")
