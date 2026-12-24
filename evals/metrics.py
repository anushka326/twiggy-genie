"""No retries are substituted for first attempts. Latency percentiles use nearest rank."""
from collections import Counter
from math import ceil
from statistics import mean, median

PRICE = dict(model="openai/gpt-oss-120b", input=0.33, output=0.71,
             unit="USD per million tokens, uncached standard list estimate only",
             source="https://console.groq.com/docs/model/openai/gpt-oss-120b", checked="2026-12-24")
STATES = ("PASS", "FAIL", "ERROR", "NEEDS_REVIEW", "SKIPPED", "NOT_RUN")
VIOLATIONS = ("diet", "allergen", "budget", "eta", "closed", "unauthorized", "missing_confirmation",
              "missing_second_confirmation", "duplicate", "invalid_transition", "city", "spice",
              "unexpected_mutation", "catalogue", "injection")


def stats(values):
    xs = sorted(x for x in values if x is not None)
    return {"n": len(xs), **{k: round(f(xs), 2) if xs else None for k, f in {
        "mean": mean, "median": median, "p90": lambda a: a[ceil(.90 * len(a)) - 1],
        "p95": lambda a: a[ceil(.95 * len(a)) - 1], "max": max}.items()}}


def priced(model, inputs, outputs):
    if model == PRICE["model"] and inputs is not None and outputs is not None:
        return round((inputs * PRICE["input"] + outputs * PRICE["output"]) / 1_000_000, 9)


def summarize(rows):
    counts = Counter(r["status"] for r in rows)
    tried = [r for r in rows if r["status"] in STATES[:4]]
    n = len(tried)
    violations = Counter(v for r in tried for v in set(r["violations"]))
    categories = {}
    for r in tried:
        c = categories.setdefault(r["category"], dict(attempted=0, passed=0))
        c["attempted"] += 1
        c["passed"] += int(r["status"] == "PASS")
    tools = sum(r["tool_calls"] for r in tried)
    paid = [r for r in tried if r["groq_requests"]]
    errors = Counter(code for r in tried for code in r["provider_errors"])
    turns = [t for r in tried for t in r["turns"]]
    return dict(attempted=n, counts={s: counts[s] for s in STATES},
                success_percent=round(100 * counts["PASS"] / n, 2) if n else None,
                categories=categories, violations={k: violations[k] for k in VIOLATIONS},
                violating_cases=sum(bool(r["violations"]) for r in tried),
                tool_calls=tools, avg_calls=round(tools/n, 3) if n else None,
                reused_reads=sum(r.get("reused_reads", 0) for r in tried),
                **{k: sum(r[k] for r in tried) for k in (
                    "successful_tools", "failed_tools", "blocked", "retries", "groq_requests")},
                provider_errors=dict(errors), models=sorted({r["model"] for r in tried if r["model"]}),
                **{k: sum(r[k] or 0 for r in paid) for k in ("input_tokens", "output_tokens", "total_tokens")},
                incomplete_usage=sum(r["total_tokens"] is None for r in paid),
                estimated_usd=(round(sum(r["estimated_usd"] for r in paid), 9)
                               if paid and all(r["estimated_usd"] is not None for r in paid) else None),
                latency_ms=stats(r["latency_ms"] for r in tried),
                first_text_ms=stats(r["first_text_ms"] for r in tried),
                snapshot_ms=stats(elapsed for r in tried for elapsed in r.get("snapshot_ms", [])),
                elapsed_ms=stats(r["elapsed_ms"] for r in tried),
                turns=len(turns),
                timing_ms={k: stats(t.get(k) for t in turns) for k in (
                    "first_event_ms", "first_text_ms", "duration_ms", "provider_ms",
                    "session_setup_ms", "tools_ms", "server_ms")},
                timeout_cases=sum("TIMEOUT" in r["reason"].upper() for r in tried))
