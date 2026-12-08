"""Name the persisted choice flag by its meaning, including short exact matches."""
from alembic import op
from sqlalchemy import Boolean, inspect

revision = "0005_mapping_user_confirmation"
down_revision = "0004_structure_mapping_selection"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("structure_mapping_selections")}
    if "confirmed_approximate" in columns and "confirmed_by_user" not in columns:
        with op.batch_alter_table("structure_mapping_selections") as batch:
            batch.alter_column("confirmed_approximate", new_column_name="confirmed_by_user",
                                existing_type=Boolean(), existing_nullable=False)


def downgrade():
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("structure_mapping_selections")}
    if "confirmed_by_user" in columns and "confirmed_approximate" not in columns:
        with op.batch_alter_table("structure_mapping_selections") as batch:
            batch.alter_column("confirmed_by_user", new_column_name="confirmed_approximate",
                                existing_type=Boolean(), existing_nullable=False)
