"""Groq's OpenAI-compatible streaming chat endpoint. No SDK logging or implicit retries."""
import json
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

import httpx


class Stop(Exception):
    """Safe errors. Never propagate a response body, provider message or arguments."""
    def __init__(self, code, message, retryable=False, delay=None):
        self.code, self.message, self.retryable, self.delay = code, message, retryable, delay
        super().__init__(code)


@dataclass(frozen=True)
class Call:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class Usage:
    prompt: int
    completion: int


class Provider(Protocol):
    def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator[str | Call | Usage]: ...


def retry_delay(value):
    if not value:
        return None
    try:
        return max(0, float(value))
    except ValueError:
        return 60  # Conservative fallback for a non-numeric Retry-After.


class Groq:
    def __init__(self, config):
        self.config = config

    async def stream(self, messages, tools):
        key = self.config.groq_api_key
        if not key:
            raise Stop("PROVIDER_UNAVAILABLE", "Genie needs a server-side Groq key.")
        payload = dict(model=self.config.groq_model, messages=messages, stream=True,
                       max_completion_tokens=850, temperature=0.1)
        if tools:
            # A sole edit function is offered only after the server resolves a
            # specific line and a user-requested action. Groq may otherwise
            # answer DONE without proposing a call on a follow-up edit.
            editing = len(tools) == 1 and tools[0]["function"]["name"] == "add_to_cart"
            payload.update(tools=tools, tool_choice="required" if editing else "auto")
        if self.config.groq_model.startswith("openai/gpt-oss-"):
            payload.update(reasoning_effort="low", include_reasoning=False)
        headers = {"Authorization": "Bearer " + key.get_secret_value()}
        chunks = {}
        usage = None
        finished = False
        try:
            async with httpx.AsyncClient(timeout=30, trust_env=False) as client:
                async with client.stream("POST", "https://api.groq.com/openai/v1/chat/completions",
                                         json=payload, headers=headers) as response:
                    if response.status_code == 429:
                        raise Stop("RATE_LIMITED", "Groq is busy. Please try again later.", True,
                                   retry_delay(response.headers.get("retry-after")))
                    if not response.is_success:
                        raise Stop("PROVIDER_UNAVAILABLE", "Groq could not process this request.",
                                   response.status_code >= 500)
                    async for line in response.aiter_lines():
                        if line == "data: [DONE]":
                            break
                        if not line.startswith("data: "):
                            continue
                        part = json.loads(line[6:])
                        usage = part.get("usage") or (part.get("x_groq") or {}).get("usage") or usage
                        for choice in part.get("choices", []):
                            delta = choice.get("delta") or {}
                            if delta.get("content"):
                                yield delta["content"]
                            for item in delta.get("tool_calls") or []:
                                block = chunks.setdefault(item["index"], ["", "", ""])
                                fn = item.get("function") or {}
                                block[0] = item.get("id") or block[0]
                                block[1] += fn.get("name") or ""
                                block[2] += fn.get("arguments") or ""
                            if choice.get("finish_reason") in ("stop", "tool_calls"):
                                finished = True
            if not finished:
                raise ValueError
            if usage:
                yield Usage(int(usage["prompt_tokens"]), int(usage["completion_tokens"]))
            for call_id, name, args in chunks.values():
                if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", call_id):
                    raise ValueError
                yield Call(call_id, name, args)
        except httpx.TimeoutException:
            raise Stop("PROVIDER_TIMEOUT", "Groq took too long. Try again.", True) from None
        except httpx.HTTPError:
            raise Stop("PROVIDER_UNAVAILABLE", "Could not reach Groq.", True) from None
        except (TypeError, ValueError, KeyError, AttributeError):
            raise Stop("INVALID_MODEL_RESPONSE", "Genie could not finish that response safely.") from None
