from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.accounts import Input

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=90)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1800)]


class CreateChat(Input):
    title: Title = "New conversation"


class RenameChat(Input):
    title: Title


class Turn(Input):
    event_id: UUID
    message: Text
    reply_to_prompt_id: UUID | None = None


class ChatInfo(BaseModel):
    conversation_id: UUID
    title: str
    updated_at: datetime
    sequence: int


class History(ChatInfo):
    state: dict
    runs: list[dict]


class Event(BaseModel):
    type: Literal["message_started", "assistant_delta", "tool_started", "tool_completed",
                  "tool_failed", "order_preview", "approval_required", "additional_approval_required",
                  "order_placed", "order_status", "recommendation", "cart", "error", "metrics", "done"]
    run_id: UUID
    conversation_id: UUID
    sequence: int
    timestamp: datetime
    data: dict


class Answer(BaseModel):
    conversation_id: UUID
    run_id: UUID
    event_id: UUID
    message: str
    state: dict
    events: list[Event]
    metrics: dict
