"""One SDK server per FastAPI app, one authenticated principal per HTTP request."""
from contextlib import nullcontext
from threading import Lock

from anyio import to_thread
from mcp import types
from mcp.server import Server, ServerRequestContext
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session
from starlette.datastructures import Headers
from starlette.types import Receive, Scope, Send

from app.core.config import Settings
from app.core.errors import unauthorized
from app.core.security import authenticate
from app.mcp.tools import TOOLS, execute

PATH = "/mcp"


async def list_tools(ctx: ServerRequestContext, params: types.PaginatedRequestParams | None):
    return types.ListToolsResult(tools=[tool.spec for tool in TOOLS.values()])


class CommerceMCP:
    def __init__(self, config: Settings, bind: Engine | Connection):
        self.config = config
        self.bind = bind
        # Isolated tests share one rollback-only Connection. A real Engine uses its pool.
        self.guard = Lock() if isinstance(bind, Connection) else nullcontext()
        self.server = Server(
            "Twiggy Genie", version="0.4.0", on_list_tools=list_tools, on_call_tool=self.call_tool,
            get_tool_input_schema=lambda name: TOOLS[name].spec.input_schema if name in TOOLS else None,
        )
        origins = config.origins.copy()
        if config.app_env != "production":
            origins.extend(["http://localhost:6274", "http://127.0.0.1:6274"])
        self.http = self.server.streamable_http_app(
            streamable_http_path=PATH, stateless_http=True, json_response=True,
            max_request_body_size=65536,
            transport_security=TransportSecuritySettings(
                allowed_hosts=config.mcp_allowed_hosts, allowed_origins=origins,
            ),
        )

    def lifespan(self):
        return self.server.session_manager.run()

    def _session(self):
        return Session(self.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")

    def _authenticate(self, token):
        with self.guard, self._session() as db:
            user = authenticate(token, db, self.config, ("api", "mcp"))
            db.expunge(user)
            return user

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        headers = Headers(scope=scope).getlist("authorization")
        if len(headers) != 1:
            raise unauthorized()
        scheme, _, token = headers[0].partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 4096 or not token.isascii():
            raise unauthorized()
        user = await to_thread.run_sync(self._authenticate, token)
        # Copy the state so sibling requests cannot inherit this identity. The SDK
        # only needs the verified principal, never the Authorization header.
        child = dict(scope, state={**scope.get("state", {}), "mcp_user": user},
                     headers=[h for h in scope["headers"] if h[0].lower() != b"authorization"])
        await self.http(child, receive, send)

    def _execute(self, user, params):
        with self.guard, self._session() as db:
            return execute(db, user, self.config, params)

    async def call_tool(self, ctx: ServerRequestContext,
                        params: types.CallToolRequestParams) -> types.CallToolResult:
        return await to_thread.run_sync(self._execute, ctx.request.state.mcp_user, params)
