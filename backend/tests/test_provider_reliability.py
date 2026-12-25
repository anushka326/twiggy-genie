import asyncio
import time
from email.utils import formatdate

import httpx
import pytest
from pydantic import SecretStr

from app.agent.provider import Groq, Stop, retry_delay, status
from tests.test_agent import Chat, chat, outcome, running, tool

pytestmark = pytest.mark.postgres


def provider(settings, monkeypatch, handler):
    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client(transport=httpx.MockTransport(handler)))
    return Groq(settings.model_copy(update={"groq_api_key": SecretStr("simulation-only")}))


def consume(llm):
    async def read():
        return [item async for item in llm.stream([], [])]
    return asyncio.run(read())


def test_cooldown_shared_no_network(settings, monkeypatch):
    requests = []

    def limit(request):
        requests.append(1)
        return httpx.Response(429, headers={"Retry-After": "864"})

    llm = provider(settings, monkeypatch, limit)
    for _ in range(2):
        with pytest.raises(Stop, match="RATE_LIMITED"):
            consume(llm)
    assert len(requests) == 1 and status(llm)["state"] == "cooldown"
    assert 860 <= status(llm)["retry_after_seconds"] <= 864
    llm.until = time.monotonic() - 1
    assert status(llm)["state"] == "available"
    with pytest.raises(Stop):
        consume(llm)
    assert len(requests) == 2


@pytest.mark.parametrize("code, detail, result", [
    (401, None, "PROVIDER_AUTH"), (403, None, "PROVIDER_AUTH"),
    (400, "context_length_exceeded", "CONTEXT_LIMIT"), (413, None, "CONTEXT_LIMIT"),
    (400, "tool_use_failed", "INVALID_MODEL_RESPONSE"), (422, None, "PROVIDER_REQUEST"),
    (503, None, "PROVIDER_UNAVAILABLE"),
])
def test_distinct_provider_errors(settings, monkeypatch, code, detail, result):
    llm = provider(settings, monkeypatch, lambda _: httpx.Response(
        code, json={"error": {"code": detail, "message": "private provider detail"}}))
    with pytest.raises(Stop) as caught:
        consume(llm)
    assert caught.value.code == result and "private" not in caught.value.message


@pytest.mark.parametrize("failure, code", [(httpx.ReadTimeout, "PROVIDER_TIMEOUT"),
                                           (httpx.ConnectError, "PROVIDER_NETWORK")])
def test_transport(settings, monkeypatch, failure, code):
    def fail(request):
        raise failure("test")
    with pytest.raises(Stop, match=code):
        consume(provider(settings, monkeypatch, fail))


def test_retry_formats():
    assert retry_delay("n/a") == retry_delay(None) == retry_delay("inf") == 60
    assert 25 < retry_delay(formatdate(time.time() + 30, usegmt=True)) <= 30


def test_filter_recovery_is_read_only_and_keeps_exclusions(chat):
    answer = chat.turn("Show me vegetarian dishes without dairy", [], [])
    assert outcome(answer) == "recommended" and answer["metrics"]["fallback"] == "filters_only"
    assert answer["metrics"]["retries"] == 1 and answer["metrics"]["tool_calls"] == 1
    assert all("dairy" not in d["allergens"] and d["veg_type"] == "veg" for d in answer["state"]["options"])
    named = chat.turn("Show vegetarian noodles without dairy", [], [])
    assert outcome(named) == "INVALID_MODEL_RESPONSE" and not named["metrics"]["tool_calls"]


def test_invalid_followup_keeps_verified_empty_search(chat):
    answer = chat.turn("Order 20 thalis under 300", [tool("search_restaurants", dish_name="thali")], [])
    assert outcome(answer) == "no_match" and answer["metrics"]["fallback"] == "verified_empty"
    assert answer["metrics"]["retries"] == 0 and answer["metrics"]["tool_calls"] == 1
    assert "₹15 each" in answer["message"]
    assert not chat.http.get("/api/cart", headers=chat.headers).json()["cart"]["items"]


def test_provider_pause_preserves_manual_workflows(db, settings):
    llm = Groq(settings.model_copy(update={"groq_api_key": SecretStr("test-only")}))
    llm.block("RATE_LIMITED", 864)
    with running(db, settings, llm) as (http, config):
        user = Chat(http, llm, config)
        assert http.get("/api/genie/status").status_code == 401
        s = http.get("/api/genie/status", headers=user.headers).json()
        assert set(s) == {"state", "retry_after_seconds"} and s["state"] == "cooldown"
        http.post("/api/cart/items", headers=user.headers, json={"dish_id": "D0001"}).raise_for_status()
        answer = user.post("Find dosa options").json()
        assert outcome(answer) == "RATE_LIMITED" and not answer["metrics"]["llm_requests"]
        assert "Discover" in answer["message"] and "343" in user.post("View cart").json()["message"]
        quote = user.post("Preview my order").json()
        assert outcome(quote) == "awaiting_approval"
        assert outcome(user.post("yes", prompt=quote["state"]["prompt"]["prompt_id"]).json()) == "placed"
