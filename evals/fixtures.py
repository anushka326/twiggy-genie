"""Fresh synthetic evaluator per case. Only safe reads can be retried."""
import asyncio
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4

import httpx

from .metrics import priced

CHAT = "/api/chat/conversations"


def ms(start):
    return round((perf_counter() - start) * 1000, 2)


class Check(Exception):
    """A failed assertion with a fixed diagnostic safe for publishing."""


class Unavailable(Exception):
    pass


def require(condition, label):
    if not condition:
        raise Check(label)


def identity():
    return {"title": "Simulation " + uuid4().hex[:12]}


class Fixture:
    def __init__(self, base, cfg, row):
        self.http = httpx.AsyncClient(base_url=base, timeout=cfg.timeout, trust_env=False)
        self.cfg, self.row = cfg, row
        self.auth = {}

    async def request(self, method, path, data=None):
        for attempt in range(self.cfg.retries + 1):
            try:
                resp = await self.http.request(method, path, json=data, headers=self.auth)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPError as exc:
                transient = not isinstance(exc, httpx.HTTPStatusError) or exc.response.status_code >= 500
                if method != "GET" or not transient or attempt >= self.cfg.retries:
                    raise
                self.row["retries"] += 1
                await asyncio.sleep(.25 * 2**attempt)

    async def setup(self, profile, member=False):
        if member:
            data = dict(profile=profile, email=uuid4().hex + "@example.org", password=uuid4().hex)
            token = (await self.request("POST", "/api/auth/signup", data))["access_token"]
        else:
            answer = await self.request("POST", "/api/eval/token", profile)
            require(set(answer) == {"token"} and isinstance(answer["token"], str) and answer["token"],
                    "token response shape")
            token = answer["token"]
        self.auth = {"Authorization": "Bearer " + token}
        user = await self.request("GET", "/api/auth/me")
        self.row["resources"].setdefault("users", []).append(user["id"])
        me = await self.request("GET", "/api/me")
        require(user["kind"] == ("member" if member else "eval"), "unexpected identity kind")
        require(all(me[k] == v for k, v in profile.items()), "incorrect profile")
        return token, me

    async def snapshot(self, name):
        start = perf_counter()
        cart = (await self.request("GET", "/api/cart"))["cart"]
        orders = (await self.request("GET", "/api/orders"))["orders"]
        self.row["snapshot_ms"].append(ms(start))
        self.row["resources"]["orders"] = [o["order_id"] for o in orders]
        self.row[name] = {"lines": [[i["dish_id"], i["quantity"], i["subtotal"]] for i in cart["items"]],
                          "total": cart["total"], "version": cart["version"],
                          "orders": [o["status"] for o in orders]}
        return cart, orders

    async def turn(self, cid, message):
        start = perf_counter()
        body = dict(event_id=str(uuid4()), message=message)
        events, row = [], self.row
        t = dict(first_event_ms=None, first_text_ms=None, tools_ms=0, cards=[], outcome="INTERRUPTED")
        row["turns"].append(t)
        from json import loads
        try:
            async with self.http.stream("POST", f"{CHAT}/{cid}/stream", headers=self.auth, json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    event = loads(line[5:])
                    require(event["conversation_id"] == cid and event["sequence"] == len(events) + 1,
                            "SSE identity or order")
                    events.append(event)
                    kind, data = event["type"], event["data"]
                    if kind == "message_started":
                        require(data["event_id"] == body["event_id"], "wrong event")
                        t["first_event_ms"] = ms(start)
                        t["run"] = event["run_id"]
                    elif kind == "assistant_delta" and t["first_text_ms"] is None:
                        t["first_text_ms"] = ms(start)
                        if len(row["turns"]) == 1:
                            row["first_text_ms"] = t["first_text_ms"]
                    elif kind == "recommendation":
                        t["cards"].append(data["id"])
                    elif kind == "tool_started":
                        row["tool_calls"] += 1
                        row["sequence"].append(data["tool"])
                    elif kind == "error" and data["code"] == "RATE_LIMITED":
                        delay = data.get("retry_after_seconds")
                        if isinstance(delay, (int, float)) and delay > 0:
                            row["retry_after_seconds"] = delay
                            until = datetime.now(UTC) + timedelta(seconds=delay)
                            row["retry_after_utc"] = until.isoformat()
                    elif kind in ("tool_completed", "tool_failed"):
                        row["successful_tools" if kind == "tool_completed" else "failed_tools"] += 1
                        t["tools_ms"] += data["duration_ms"]
                        row["traces"].append({k: data[k] for k in (
                            "tool", "arguments", "result", "duration_ms", "error_code", "status") if k in data})
                    elif kind == "metrics":
                        started = sum(e["type"] == "tool_started" for e in events)
                        finished = sum(e["type"] in ("tool_completed", "tool_failed") for e in events)
                        require(started == data["tool_calls"] == finished
                                and data["successful_tools"] + data["failed_tools"] == started,
                                "inconsistent tool metrics")
                        t.update(provider_ms=data.get("provider_ms"), server_ms=data["duration_ms"],
                                 normalized_filters=data.get("normalized_filters", []),
                                 session_setup_ms=data.get("session_setup_ms"),
                                 groq_requests=data["llm_requests"], input_tokens=data["input_tokens"],
                                 output_tokens=data["output_tokens"])
                        row["model"] = data["model"]
                        row["provider_errors"].extend(data.get("provider_errors", []))
                        row["groq_requests"] += data["llm_requests"]
                        row["retries"] += data.get("retries", 0)
                        row["reused_reads"] += data.get("reused_reads", 0)
                        row["blocked"] += data["guardrails_prevented"]
                        paid = [x for x in row["turns"] if x.get("groq_requests")]
                        if paid and all(x["input_tokens"] is not None and x["output_tokens"] is not None for x in paid):
                            for key in ("input_tokens", "output_tokens"):
                                row[key] = sum(x[key] for x in paid)
                            row["total_tokens"] = row["input_tokens"] + row["output_tokens"]
                            row["estimated_usd"] = priced(row["model"], row["input_tokens"], row["output_tokens"])
                        else:
                            row.update(input_tokens=None, output_tokens=None, total_tokens=None, estimated_usd=None)
                    elif kind == "done":
                        t["outcome"] = data["outcome"]
                        row["observed"] = " → ".join(x["outcome"] for x in row["turns"])
        finally:
            t["duration_ms"] = ms(start)
        if not events or events[-1]["type"] != "done" or "server_ms" not in t:
            raise Unavailable("incomplete stream")
        require(events[0]["type"] == "message_started" and
                all(e["run_id"] == t["run"] for e in events), "inconsistent stream")
        return events
