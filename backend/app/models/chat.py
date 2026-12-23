"""One completed run represents an ordered pair of chat messages."""
from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, User


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey(User.id))
    title: Mapped[str]
    state: Mapped[dict] = mapped_column(JSONB, default=dict)
    pending: Mapped[str | None]  # Encrypted, only the coordinator can read it.
    sequence: Mapped[int] = mapped_column(default=0)
    active_run: Mapped[UUID | None]
    busy_until: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())
    __table_args__ = (sa.Index("ix_chat_owner_time", "user_id", "updated_at"),)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(sa.ForeignKey(Conversation.id))
    event_id: Mapped[UUID]
    sequence: Mapped[int]
    message: Mapped[str]
    reply_to_prompt_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())
    response: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    __table_args__ = (
        sa.UniqueConstraint("conversation_id", "event_id", name="uq_chat_event"),
        sa.UniqueConstraint("conversation_id", "sequence", name="uq_chat_sequence"),
    )
