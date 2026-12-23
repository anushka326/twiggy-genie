"""Read only server-side settings. Never include raw values in configuration errors."""
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

ROOT = Path(__file__).resolve().parents[3]


def postgres_url(raw: SecretStr) -> URL:
    try:
        url = make_url(raw.get_secret_value())
        if (url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}
                or not url.database or not url.host):
            raise ValueError
        url = url.set(drivername="postgresql+psycopg")
        if url.host not in {"127.0.0.1", "localhost", "::1"}:
            mode = url.query.get("sslmode", "require")
            if mode not in {"require", "verify-ca", "verify-full"}:
                raise ValueError
            url = url.update_query_dict({"sslmode": mode})
        return url
    except Exception:
        raise ValueError("Invalid PostgreSQL configuration") from None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8-sig", extra="ignore",
        hide_input_in_errors=True, env_ignore_empty=True, populate_by_name=True,
    )
    app_env: Literal["dev", "development", "test", "production"] = "development"
    database_url: SecretStr
    test_database_url: SecretStr | None = None
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_issuer: str = "twiggy-genie"
    jwt_api_audience: str = "twiggy-api"
    jwt_mcp_audience: str = "twiggy-mcp"
    access_token_ttl_minutes: int = Field(
        default=30, gt=0, le=1440,
        validation_alias=AliasChoices("ACCESS_TOKEN_TTL_MINUTES", "ACCESS_TOKEN_EXPIRE_MINUTES"),
    )
    allowed_web_origin: str = "http://localhost:5173"
    mcp_allowed_hosts: list[str] = [
        "localhost", "localhost:*", "127.0.0.1", "127.0.0.1:*", "[::1]", "[::1]:*",
    ]
    travel_speed_kmh: int = Field(default=20, gt=0, le=150)
    confirmation_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    simulator_seconds: tuple[int, int, int, int] = (30, 60, 120, 180)
    llm_provider: Literal["groq"] = "groq"
    groq_api_key: SecretStr | None = None
    groq_model: str = Field("openai/gpt-oss-120b", max_length=120,
                            validation_alias=AliasChoices("GROQ_MODEL", "LLM_MODEL"))
    mcp_server_url: str = Field("http://127.0.0.1:8000/mcp",
                                validation_alias=AliasChoices("MCP_SERVER_URL", "MCP_URL"))
    agent_max_tool_calls: int = Field(10, ge=1, le=20)
    agent_max_iterations: int = Field(6, ge=1, le=12,
                                      validation_alias=AliasChoices("AGENT_MAX_ITERATIONS", "AGENT_MAX_ROUNDS"))
    agent_request_timeout: float = Field(90, gt=0, le=240,
                                         validation_alias=AliasChoices("AGENT_REQUEST_TIMEOUT", "AGENT_TIMEOUT_SECONDS"))
    agent_max_context_messages: int = Field(12, ge=2, le=40)
    agent_tool_timeout: float = Field(35, gt=0, le=120)
    agent_tracking_seconds: int = Field(200, ge=1, le=300)

    @property
    def agent_origin(self):
        return self.mcp_server_url.removesuffix("/mcp")

    @property
    def origins(self) -> list[str]:
        return [s.strip().rstrip("/") for s in self.allowed_web_origin.split(",") if s.strip()]

    @field_validator("database_url", "test_database_url")
    @classmethod
    def valid_database(cls, value):
        if value:
            postgres_url(value)
        return value

    @model_validator(mode="after")
    def validate_boundaries(self):
        from app.mcp.client import endpoint
        if endpoint(self.agent_origin) != self.mcp_server_url:
            raise ValueError("Use the exact trusted MCP URL ending in /mcp")
        if any(b <= a for a, b in zip((0, *self.simulator_seconds), self.simulator_seconds)):
            raise ValueError("Order transition times must be positive and increasing")
        if self.jwt_api_audience == self.jwt_mcp_audience:
            raise ValueError("Token audiences must differ")
        if not self.mcp_allowed_hosts or any(
            not host or "*" in host.removesuffix(":*") or "/" in host for host in self.mcp_allowed_hosts
        ):
            raise ValueError("List explicit MCP host names with optional ports")
        if any(not s.startswith(("http://", "https://")) or "*" in s for s in self.origins):
            raise ValueError("Provide explicit web origins")
        if self.test_database_url:
            main, test = map(postgres_url, (self.database_url, self.test_database_url))
            if (main.host, main.database) == (test.host, test.database):
                raise ValueError("Test and application databases must be distinct")
        return self


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        fields = ", ".join(str(err["loc"][0]) if err["loc"] else "settings"
                           for err in exc.errors(include_input=False))
        raise RuntimeError(f"Check the root .env configuration ({fields})") from None
