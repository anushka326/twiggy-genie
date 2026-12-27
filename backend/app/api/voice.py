"""Optional authenticated speech-to-text fallback using Groq Whisper (no disk storage)."""
import httpx
from fastapi import APIRouter, File, Form, Request, UploadFile

from app.agent.policy import safe_text
from app.agent.provider import Groq, Stop, retry_delay
from app.api.accounts import Bearer
from app.core.errors import ApiError, unauthorized
from app.core.security import authenticate
from app.core.database import get_session
from typing import Annotated
from fastapi import Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/voice", tags=["Voice"])

MAX_AUDIO_BYTES = 5 * 1024 * 1024
ALLOWED_AUDIO_TYPES = {
    "audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/mp3",
    "audio/wav", "audio/x-wav", "audio/m4a", "audio/x-m4a", "audio/flac",
}
EXT_MAP = {
    "audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4",
    "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav",
    "audio/x-wav": "wav", "audio/m4a": "m4a", "audio/x-m4a": "m4a", "audio/flac": "flac",
}


@router.post("/transcribe")
async def transcribe(
    request: Request,
    auth: Bearer,
    db: Annotated[Session, Depends(get_session)],
    file: UploadFile = File(...),
    lang: str = Form("en-IN"),
):
    if not auth:
        raise unauthorized()
    config = request.app.state.settings
    purposes = ("api",) if config.app_env == "production" else ("api", "mcp")
    authenticate(auth.credentials, db, config, purposes)
    provider = request.app.state.provider
    if isinstance(provider, Groq):
        try:
            provider.check()
        except Stop as exc:
            raise ApiError(429 if exc.code == "RATE_LIMITED" else 503, exc.code, exc.message) from None
    key = config.groq_api_key
    if not key:
        raise ApiError(503, "STT_UNAVAILABLE", "Server transcription is unavailable. Type your message instead.")
    ctype = (file.content_type or "audio/webm").split(";")[0].strip().lower()
    if ctype not in ALLOWED_AUDIO_TYPES:
        raise ApiError(415, "UNSUPPORTED_MEDIA", "Unsupported audio format.")
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise ApiError(400, "EMPTY_AUDIO", "No audio data received.")
    if len(data) > MAX_AUDIO_BYTES:
        raise ApiError(413, "AUDIO_TOO_LARGE", "Audio clip must be under 5 MB.")
    language = "hi" if lang.lower().startswith("hi") else "en"
    filename = f"clip.{EXT_MAP[ctype]}"
    try:
        async with httpx.AsyncClient(timeout=25, trust_env=False) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": "Bearer " + key.get_secret_value()},
                data={"model": "whisper-large-v3-turbo", "language": language, "response_format": "json"},
                files={"file": (filename, data, ctype)},
            )
    except httpx.HTTPError:
        raise ApiError(503, "STT_UNAVAILABLE", "Transcription service unreachable. Type instead.") from None
    finally:
        del data
    if response.status_code == 429:
        if isinstance(provider, Groq):
            provider.block("RATE_LIMITED", retry_delay(response.headers.get("retry-after")))
        raise ApiError(429, "RATE_LIMITED", "Voice transcription rate-limited. Type instead.")
    if not response.is_success:
        raise ApiError(503, "STT_UNAVAILABLE", "Could not transcribe audio. Try again or type instead.")
    try:
        text = str(response.json().get("text") or "")
    except ValueError:
        raise ApiError(503, "STT_UNAVAILABLE", "Could not read transcription output.") from None
    return {"ok": True, "text": safe_text(text).strip()[:1800]}
