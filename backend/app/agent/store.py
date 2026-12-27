"""Durable chat claims. No open transaction spans an HTTP or model call."""
import base64
import hmac
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.policy import safe_text
from app.agent.recall import wants_memory
from app.services import memory as tastes_service
from app.core.errors import ApiError, unauthorized
from app.core.security import authenticate
from app.models.chat import AgentRun, Conversation
from app.models.foundation import Profile, Restaurant
from app.schemas.chat import ChatInfo, History, Turn


@dataclass
class Work:
    conversation_id: UUID
    run_id: UUID
    event_id: UUID
    message: str
    reply: UUID | None
    state: dict
    profile: dict
    history: list
    pending: dict | None = field(default=None, repr=False)
    memory: tastes_service.Memory | None = field(default=None, repr=False)
    memory_edit: object = field(default=None, repr=False)
    city_cuisines: list[str] = field(default_factory=list)


def info(chat):
    return ChatInfo(conversation_id=chat.id, title=chat.title, updated_at=chat.updated_at,
                    sequence=chat.sequence)


def owned(db, uid, cid, *, lock=False):
    stmt = select(Conversation).where(Conversation.id == cid, Conversation.user_id == uid)
    chat = db.scalar(stmt.with_for_update() if lock else stmt)
    if chat is None:
        raise ApiError(404, "NOT_FOUND", "Conversation not found.")
    return chat


def describe(db, uid, cid, before, limit):
    chat = owned(db, uid, cid)
    stmt = select(AgentRun).where(AgentRun.conversation_id == chat.id)
    if before is not None:
        stmt = stmt.where(AgentRun.sequence < before)
    rows = db.scalars(stmt.order_by(AgentRun.sequence.desc()).limit(limit)).all()
    return History(**info(chat).model_dump(), state=chat.state, runs=[
        dict(run_id=r.id, event_id=r.event_id, sequence=r.sequence, created_at=r.created_at,
             message=r.message, response=r.response) for r in reversed(rows)
    ])


def create(db, uid, title):
    chat = Conversation(user_id=uid, title=safe_text(title))
    db.add(chat)
    db.flush()
    return info(chat)


def listing(db, uid, offset, limit):
    return [info(c) for c in db.scalars(select(Conversation).where(Conversation.user_id == uid)
            .order_by(Conversation.updated_at.desc(), Conversation.id).offset(offset).limit(limit))]


def rename(db, uid, cid, title):
    chat = owned(db, uid, cid, lock=True)
    chat.title = safe_text(title)
    return info(chat)


def tracking_allowed(db, uid, cid, order_id):
    chat = owned(db, uid, cid)
    if str(order_id) not in chat.state.get("orders", []):
        raise ApiError(404, "NOT_FOUND", "Order reference not found.")


class Store:
    def __init__(self, config, bind, guard):
        self.config, self.bind, self.guard = config, bind, guard
        # Domain separation. A rotation invalidates outstanding prompts safely.
        key = hmac.digest(config.jwt_secret.get_secret_value().encode(), b"twiggy:chat:pending:v1", "sha256")
        self.box = Fernet(base64.urlsafe_b64encode(key))

    def transaction(self, callback, *args):
        with self.guard, Session(self.bind, expire_on_commit=False,
                                 join_transaction_mode="create_savepoint") as db, db.begin():
            return callback(db, *args)

    def authorized(self, db, bearer, callback, *args):
        if not bearer:
            raise unauthorized()
        purposes = ("api",) if self.config.app_env == "production" else ("api", "mcp")
        user = authenticate(bearer.credentials, db, self.config, purposes)
        return callback(db, user.id, *args)

    def start(self, db, uid, cid, data: Turn):
        chat = owned(db, uid, cid, lock=True)
        message = safe_text(data.message)
        previous = db.scalar(select(AgentRun).where(AgentRun.conversation_id == cid,
                                                    AgentRun.event_id == data.event_id))
        if previous:
            if previous.message != message or previous.reply_to_prompt_id != data.reply_to_prompt_id:
                raise ApiError(409, "EVENT_CONFLICT", "Use a new event ID for a different turn.")
            if previous.response:
                return previous.response
            raise ApiError(409, "RUN_PENDING", "Check history before sending another request.")
        now = datetime.now(UTC)
        if chat.active_run and chat.busy_until > now:
            raise ApiError(409, "CHAT_BUSY", "Wait for the previous message to finish.")
        profile = db.get(Profile, uid)
        if not profile:
            raise ApiError(404, "NOT_FOUND", "Profile not found.")
        public = dict(city=profile.city, diet=profile.diet, allergens=profile.allergens,
                      budget=profile.budget, version=profile.version)
        state = {**chat.state}
        state.pop("usual", None)  # Legacy first-line hint is superseded by owner history.
        # A profile edit changes eligibility and distance. Keep receipts and
        # conversation limits, but don't resolve "the first one" from an old pin.
        if state.get("profile_version") != profile.version:
            for key in ("options", "focus", "restaurant"):
                state.pop(key, None)
        state["profile_version"] = profile.version
        pending = None
        if chat.pending and not chat.active_run:
            try:
                parsed = json.loads(self.box.decrypt(chat.pending.encode()))
                if (parsed["owner"] == str(uid) and parsed["conversation"] == str(cid)
                        and parsed["version"] == profile.version):
                    pending = parsed
            except (InvalidToken, ValueError, KeyError):
                pass
        if chat.active_run:
            state.update(stage="PREVIEW_INVALIDATED", uncertain=True)
        if not pending:
            state.pop("prompt", None)
            if state.get("stage", "").startswith("AWAITING"):
                state["stage"] = "PREVIEW_INVALIDATED"
        history = []
        recent = db.scalars(select(AgentRun).where(AgentRun.conversation_id == cid)
                            .order_by(AgentRun.sequence.desc())
                            .limit(self.config.agent_max_context_messages // 2)).all()
        for row in reversed(recent):
            if (row.response and row.response.get("state", {}).get("profile_version") == profile.version
                    and not row.response.get("metrics", {}).get("memory")):
                history.extend([{"role": "user", "content": row.message[:400]},
                                {"role": "assistant", "content": row.response["message"][:450]}])
        rid = uuid4()
        chat.active_run = rid
        chat.busy_until = now + timedelta(seconds=self.config.agent_request_timeout + 45)
        chat.sequence += 1
        chat.updated_at = now
        chat.pending = None  # reserve the proof exactly once before dispatch
        chat.state = {**state, "stage": "RUNNING", "prompt": None}
        db.add(AgentRun(id=rid, conversation_id=cid, event_id=data.event_id,
                        sequence=chat.sequence, message=message, reply_to_prompt_id=data.reply_to_prompt_id))
        city_cuisines = list(db.scalars(
            select(Restaurant.cuisine).where(Restaurant.city == profile.city, Restaurant.is_open.is_(True))
            .distinct().order_by(Restaurant.cuisine)
        ).all())
        tastes = tastes_service.snapshot(db, uid) if wants_memory(message) else None
        return Work(cid, rid, data.event_id, message, data.reply_to_prompt_id,
                    state, public, history, pending, tastes, city_cuisines=city_cuisines)

    def finish(self, db, work, result):
        chat = db.get(Conversation, work.conversation_id, with_for_update=True)
        if chat is None or chat.active_run != work.run_id:
            raise ApiError(409, "RUN_EXPIRED", "This run lost its reservation. Check history.")
        if work.memory_edit is not None:
            tastes_service.update(db, chat.user_id, None if work.memory_edit == "clear" else work.memory_edit)
        chat.state = work.state
        if work.pending:
            payload = dict(work.pending, owner=str(chat.user_id), conversation=str(chat.id),
                           version=work.profile["version"])
            chat.pending = self.box.encrypt(json.dumps(payload).encode()).decode()
        chat.updated_at = datetime.now(UTC)
        chat.busy_until = chat.active_run = None
        db.get(AgentRun, work.run_id).response = result
