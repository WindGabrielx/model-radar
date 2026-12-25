"""Load core.fact_benchmark_score for past days from the raw /benchmarks responses (raw-first, CLAUDE.md §3).

    python scripts/backfill_benchmark_scores.py           # every openrouter_benchmarks document in MongoDB
    python scripts/backfill_benchmark_scores.py --spool   # from data/raw_spool/*raw_openrouter*.jsonl* instead
Idempotent (upsert on the natural key). Run after migration 016; the daily or_benchmarks step keeps it current.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from jobs.openrouter import benchmark_score_rows  # noqa: E402
from tracker.common import ROOT, RawStore, load_env, pg_connect, upsert  # noqa: E402

KEY = ["snapshot_date", "source", "model_permaslug", "benchmark", "display_name"]


def raw_docs():
    if "--spool" in sys.argv:
        for path in sorted((ROOT / "data" / "raw_spool").glob("*raw_openrouter.jsonl*")):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    doc = json.loads(line)
                    if doc.get("source") == "openrouter_benchmarks":
                        yield doc
        return
    raw = RawStore()
    if raw.mode != "mongo":
        sys.exit(f"MongoDB unreachable: {raw.error} (use --spool to read local spool files)")
    yield from raw.db["raw_openrouter"].find({"source": "openrouter_benchmarks"}).sort("fetched_date", 1)


if __name__ == "__main__":
    load_env()
    conn = pg_connect("WRITER")
    cur = conn.cursor()
    cur.execute("SELECT alias, model_id FROM core.map_model_alias WHERE alias_source IN ('permaslug','openrouter_id')")
    amap = dict(cur.fetchall())
    for doc in raw_docs():
        payload = doc.get("payload")
        if not isinstance(payload, dict):
            continue
        rows = benchmark_score_rows(payload, date.fromisoformat(doc["fetched_date"]), amap)
        n = upsert(cur, "core.fact_benchmark_score", rows, KEY)
        conn.commit()
        print(f"{doc['fetched_date']}: {n} rows")
    conn.close()
