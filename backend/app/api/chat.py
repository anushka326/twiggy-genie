"""Authenticated JSON and fetch-based SSE clients share a single turn executor."""
import asyncio
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from anyio import to_thread
from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import SQLAlchemyError

from app.agent import policy, store, tools
from app.agent.engine import Run
from app.api.accounts import Bearer
from app.core.errors import ApiError
from app.schemas.chat import Answer, ChatInfo, CreateChat, Event, History, RenameChat, Turn

router = APIRouter(prefix="/api/chat/conversations", tags=["Genie"])


async def transaction(request, auth, action, *args):
    db = request.app.state.chat
    return await to_thread.run_sync(db.transaction, db.authorized, auth, action, *args)


@router.post("", status_code=201, response_model=ChatInfo)
async def create(request: Request, auth: Bearer, data: CreateChat = CreateChat()):
    return await transaction(request, auth, store.create, data.title)


@router.get("", response_model=list[ChatInfo])
async def listing(request: Request, auth: Bearer, offset: int = Query(0, ge=0),
                  limit: int = Query(20, ge=1, le=50)):
    return await transaction(request, auth, store.listing, offset, limit)


@router.get("/{cid}", response_model=History)
async def history(request: Request, auth: Bearer, cid: UUID, before: int | None = Query(None, ge=1),
                  limit: int = Query(20, ge=1, le=50)):
    return await transaction(request, auth, store.describe, cid, before, limit)


@router.patch("/{cid}", response_model=ChatInfo)
async def rename(request: Request, auth: Bearer, cid: UUID, data: RenameChat):
    return await transaction(request, auth, store.rename, cid, data.title)


def frame(event):
    return f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


def stream(iterator):
    return StreamingResponse(iterator, media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


async def dispatch(app, token, work, publish):
    if isinstance(work, dict):
        for event in work["events"]:
            publish(event)
        return work
    run = Run(app.state.settings, work, app.state.provider, publish)
    result = await run.execute(token)
    db = app.state.chat
    try:
        await to_thread.run_sync(db.transaction, db.finish, work, result)
    except (SQLAlchemyError, ApiError):
        raise ApiError(503, "SAVE_UNCERTAIN", "Check history before making another change.") from None
    publish(result["events"][-1])
    return result


def submit(app, token, work, publish):
    # A dropped HTTP connection cannot restart or cancel an in-flight purchase.
    task = asyncio.create_task(dispatch(app, token, work, publish))
    app.state.turns.add(task)

    def finished(done):
        app.state.turns.discard(done)
        if not done.cancelled():
            done.exception()  # retrieve even if the HTTP listener disconnected
        publish(None)

    task.add_done_callback(finished)
    return task


@router.post("/{cid}/messages", response_model=Answer)
async def message(request: Request, auth: Bearer, cid: UUID, data: Turn):
    work = await transaction(request, auth, request.app.state.chat.start, cid, data)
    return await asyncio.shield(submit(request.app, auth.credentials, work, lambda _: None))


@router.post("/{cid}/stream")
async def events(request: Request, auth: Bearer, cid: UUID, data: Turn):
    work = await transaction(request, auth, request.app.state.chat.start, cid, data)
    queue = asyncio.Queue()
    task = submit(request.app, auth.credentials, work, queue.put_nowait)

    async def listen():
        index = 0
        while (event := await queue.get()) is not None:
            index += 1
            yield frame(event)
        if task.exception():
            for kind, detail in [("error", {"code": "SAVE_UNCERTAIN", "retryable": False,
                                            "message": "Check history before making another change."}),
                                 ("done", {"outcome": "SAVE_UNCERTAIN"})]:
                index += 1
                yield frame(Event(type=kind, run_id=work.run_id, conversation_id=cid, sequence=index,
                                  timestamp=datetime.now(UTC), data=detail).model_dump(mode="json"))
    return stream(listen())


@router.get("/{cid}/orders/{order_id}/stream")
async def tracking(request: Request, auth: Bearer, cid: UUID, order_id: UUID):
    await transaction(request, auth, store.tracking_allowed, cid, order_id)
    config = request.app.state.settings

    async def follow():
        run_id, index, previous = uuid4(), 0, None

        def update(kind, data):
            nonlocal index
            index += 1
            return frame(Event(type=kind, run_id=run_id, conversation_id=cid, sequence=index,
                               timestamp=datetime.now(UTC), data=data).model_dump(mode="json"))

        outcome = "timeout"
        try:
            async with asyncio.timeout(config.agent_tracking_seconds):
                async with tools.session(config, auth.credentials) as (client, specs):
                    while not await request.is_disconnected():
                        async with asyncio.timeout(config.agent_tool_timeout):
                            result = await client.call_tool("track_order", {"order_id": str(order_id)})
                        if result.is_error:
                            raise ValueError
                        order = result.structured_content["order"]
                        if order["status"] != previous:
                            previous = order["status"]
                            yield update("order_status", policy.clean(order))
                        if previous in ("DELIVERED", "CANCELLED"):
                            outcome = previous
                            break
                        await asyncio.sleep(10)
        except TimeoutError:
            pass
        except Exception:
            outcome = "TRACKING_UNAVAILABLE"
            yield update("error", {"code": outcome, "retryable": True,
                                   "message": "Could not refresh this order."})
        yield update("done", {"outcome": outcome})

    return stream(follow())
