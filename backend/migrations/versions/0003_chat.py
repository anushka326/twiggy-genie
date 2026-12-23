"""Add conversation state and ordered, idempotent chat runs."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_chat"
down_revision = "0002_commerce"
branch_labels = depends_on = None


def upgrade():
    schema = op.get_context().opts["version_table_schema"]
    op.create_table("conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey(f"{schema}.users.id"), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("state", JSONB, nullable=False),
        sa.Column("pending", sa.Text()),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("active_run", sa.Uuid()),
        sa.Column("busy_until", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        schema=schema)
    op.create_index("ix_chat_owner_time", "conversations", ["user_id", "updated_at"], schema=schema)
    op.create_table("agent_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey(f"{schema}.conversations.id"), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("reply_to_prompt_id", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("response", JSONB),
        sa.UniqueConstraint("conversation_id", "event_id", name="uq_chat_event"),
        sa.UniqueConstraint("conversation_id", "sequence", name="uq_chat_sequence"),
        schema=schema)


def downgrade():
    raise RuntimeError("Forward-only migration. Preserve conversation history.")
