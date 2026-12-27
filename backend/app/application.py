import asyncio
import json
import logging
from collections import OrderedDict
from contextlib import asynccontextmanager
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException
from starlette.routing import Route

from app.api.accounts import router
from app.api.chat import router as chat_router
from app.api.voice import router as voice_router
from app.agent.provider import Groq
from app.agent.store import Store
from app.models.chat import AgentRun, Conversation
from app.api.commerce import router as commerce_router
from app.core.config import Settings, load_settings
from app.core.database import build_engine, get_session
from app.core.errors import ApiError
from app.mcp.server import PATH, CommerceMCP
from app.models.foundation import Dish, FoodMemory, Restaurant, User, Profile
from app.models.commerce import Cart, CartItem, CartRequest, Confirmation, Order, OrderItem, OrderEvent

logger = logging.getLogger("uvicorn.error")


def error(status: int, code: str, message: str, field: str | None = None,
          details: dict | None = None) -> JSONResponse:
    info = dict(code=code, message=message, retryable=status in (429, 503))
    if field:
        info["field"] = field
    if details:
        info["details"] = details
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else {}
    if status == 429:
        headers["Retry-After"] = "60"
    return JSONResponse({"ok": False, "error": info}, status, headers=headers)


class RateLimit:
    """Bounded per-process protection for the prototype. Called on the event loop."""
    limits = {"/api/auth/login": 30, "/api/auth/signup": 20, "/api/eval/token": 120,
              PATH: 240, "/api/chat": 45, "/api/voice/transcribe": 20}

    def __init__(self):
        self.windows = OrderedDict()

    def exceeded(self, request: Request) -> bool:
        path = request.url.path
        if path.startswith("/api/chat/"):
            path = "/api/chat"
        if path not in self.limits or (path != PATH and request.method != "POST"):
            return False
        now = monotonic()
        key = (request.client.host if request.client else "local", path)
        start, count = self.windows.pop(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        self.windows[key] = (start, count + 1)
        if len(self.windows) > 4096:
            self.windows.popitem(last=False)
        return count >= self.limits[path]


def create_app(settings: Settings | None = None, engine: Engine | Connection | None = None, *, provider=None):
    config = settings or load_settings()
    limiter = RateLimit()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            async with mcp.lifespan():
                yield
                if app.state.turns:
                    await asyncio.gather(*app.state.turns, return_exceptions=True)
        finally:
            if engine is None:
                app.state.engine.dispose()

    app = FastAPI(title="Twiggy Commerce API", version="0.5.0", lifespan=lifespan)
    app.state.settings = config
    app.state.engine = engine if engine is not None else build_engine(config.database_url)

    @app.middleware("http")
    async def request_summary(request: Request, call_next):
        started = monotonic()
        trace = uuid4().hex
        try:
            if limiter.exceeded(request):
                response = error(429, "RATE_LIMITED", "Try again later.")
            else:
                response = await call_next(request)
        except Exception as exc:
            # Avoid exposing request bodies, DB connection details or validation inputs.
            logger.error(json.dumps({"request_id": trace, "exception": type(exc).__name__}))
            response = error(500, "INTERNAL_ERROR", "Unable to complete request.")
        response.headers["X-Request-ID"] = trace
        response.headers["Cache-Control"] = "no-store"
        logger.info(json.dumps({"request_id": trace, "method": request.method,
                                "route": getattr(request.scope.get("route"), "path", "unmatched"),
                                "status": response.status_code,
                                "ms": round((monotonic() - started) * 1000, 1)}))
        return response

    app.add_middleware(CORSMiddleware, allow_origins=config.origins,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])

    @app.exception_handler(ApiError)
    async def domain_error(request, exc):
        return error(exc.status, exc.code, exc.message, details=exc.details)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        location = exc.errors()[0]["loc"]
        # Avoid reflecting caller-supplied keys or secret values.
        allowed = {"city", "diet", "allergens", "address", "lat", "lng", "budget",
                   "email", "password", "profile", "restaurant_id", "dish_id", "quantity",
                   "order_id", "confirmation_id", "additional_confirmation_id", "approval",
                   "max_total", "max_eta_minutes", "exclude_allergens", "limits"}
        field = next((k for k in reversed(location) if k in allowed), None)
        return error(422, "INVALID_INPUT", "Check the required fields and values.", field)

    @app.exception_handler(SQLAlchemyError)
    async def unavailable(request, exc):
        return error(503, "TEMPORARILY_UNAVAILABLE", "Database operation unavailable.")

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error(exc.status_code, "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR",
                     "Resource unavailable.")

    @app.get("/health", tags=["Service"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["Service"])
    def ready(db: Annotated[Session, Depends(get_session)]):
        # Check access to all migrated tables and the presence of the catalogue.
        probes = [select(model).exists() for model in (
            Restaurant, Dish, User, Profile, Cart, CartItem, CartRequest,
            Confirmation, Order, OrderItem, OrderEvent, Conversation, AgentRun, FoodMemory,
        )]
        present = db.execute(select(*probes)).one()
        if not all(present[:2]):
            raise ApiError(503, "CATALOGUE_UNAVAILABLE", "Catalogue has not been seeded.")
        return {"status": "ready"}

    app.include_router(router)
    app.include_router(commerce_router)
    app.include_router(chat_router)
    app.include_router(voice_router)
    # An ASGI route passes the original path to the SDK, with no mount redirect.
    mcp = CommerceMCP(config, app.state.engine)
    app.state.chat = Store(config, app.state.engine, mcp.guard)
    app.state.provider = provider or Groq(config)
    app.state.turns = set()
    app.router.routes.append(Route(PATH, endpoint=mcp, name="mcp"))
    return app
