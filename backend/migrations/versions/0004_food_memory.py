"""Optional per-owner taste settings. Order history remains authoritative."""
import sqlalchemy as sa
from alembic import op

revision = "0004_food_memory"
down_revision = "0003_chat"
branch_labels = depends_on = None


def upgrade():
    schema = op.get_context().opts["version_table_schema"]
    op.create_table(
        "food_memory",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey(f"{schema}.users.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("cuisine", sa.Text()),
        sa.Column("spice", sa.Text()),
        sa.Column("learn_after", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("spice IN ('mild','medium','spicy')", name="memory_spice"),
        schema=schema,
    )


def downgrade():
    op.drop_table("food_memory", schema=op.get_context().opts["version_table_schema"])
