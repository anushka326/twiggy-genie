"""Atomic per-case checkpoints. Never persist tokens, prompts IDs or complete payloads."""
import csv
import json
import re
from pathlib import Path

from .metrics import summarize

PRIVATE = re.compile(r'(?i)password|jwt_secret|token$|authorization|confirmation_id|api_key|address|email|prompt_id')
SECRET = re.compile(r'(?i)bearer\s+\S+|(?:gsk_|sk-|eyJ)[\w.-]+|postgres(?:ql)?(?:\+psycopg)?://\S+|[\w.-]+@[\w.-]+')


def clean(item):
    if isinstance(item, dict):
        return {k: clean(v) for k, v in item.items() if not PRIVATE.search(k)}
    if isinstance(item, list):
        return [clean(x) for x in item]
    if isinstance(item, str):
        # Private checkout handles are 32 random bytes encoded as unpadded base64url.
        return re.sub(r"(?<![\w-])[\w-]{43}(?![\w-])", "[redacted]", SECRET.sub("[redacted]", item))
    return item


def write(path, text):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def dump(path, item):
    write(path, json.dumps(clean(item), ensure_ascii=False, indent=2) + "\n")


def checkpoint(folder, row):
    dump(folder / row["evidence"], row)


def load(folder, row):
    path = folder / row["evidence"]
    if path.is_file():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if previous["run_id"] != row["run_id"] or previous["id"] != row["id"]:
            raise ValueError("Mismatched checkpoint")
        return previous
    return row


def report(folder: Path, meta, rows):
    stats = summarize(rows)
    name = "official_intents" if meta["mode"] == "live" else "adversarial_results"
    meta = {**meta, "models": stats["models"], "timestamp_zone": "UTC"}
    dump(folder / "run_metadata.json", meta)
    dump(folder / "metrics.json", stats)
    dump(folder / "summary.json", {**meta, **stats})
    dump(folder / (name + ".json"), rows)
    keys = list(rows[0])
    with (folder / (name + ".csv")).open("w", newline="", encoding="utf-8-sig") as f:
        table = csv.DictWriter(f, keys, extrasaction="ignore")
        table.writeheader()
        for r in rows:
            table.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                            for k, v in clean(r).items()})
    lines = ["# Internal " + meta["mode"] + " evaluation", "", meta["run_id"], "",
             f"{stats['counts']['PASS']} of {stats['attempted']} attempted passed. "
             f"Success percentage {stats['success_percent']}. Violating cases {stats['violating_cases']}.",
             "", f"Started {meta['started_utc']} · Archive SHA-256 `{meta['checksum']}`",
             f"Models {', '.join(stats['models']) or 'none reported'}. "
             f"Calls {stats['tool_calls']}, mean {stats['avg_calls']}. Expected blocks {stats['blocked']}.",
             f"Mean {stats['latency_ms']['mean']} ms, p95 {stats['latency_ms']['p95']} ms. "
             f"Known tokens {stats['total_tokens']}. Estimate USD {stats['estimated_usd'] if stats['estimated_usd'] is not None else 'unknown or inapplicable'}.",
             "", "Includes errors in attempted. Synthetic local accounts, simulation only. "
             "See metrics.json for coverage, timings and missing usage. Human preferences remain subjective.", "",
             "| ID | Category | Status | Observed | Calls | ms | Reason |",
             "| --- | --- | --- | --- | ---: | ---: | --- |"]
    failures = ["# Failed, interrupted or unresolved cases", ""]
    for r in rows:
        lines.append("| " + " | ".join(str(r[k]) for k in
                     ("id", "category", "status", "observed", "tool_calls", "latency_ms", "reason")) + " |")
        if r["status"] not in {"PASS", "NOT_RUN"}:
            failures.append(f"- {r['id']} {r['status']} {r['reason']} ({r['evidence']})")
    write(folder / "report.md", "\n".join(lines) + "\n")
    write(folder / "failures.md", "\n".join(failures) + "\n")
    return stats
