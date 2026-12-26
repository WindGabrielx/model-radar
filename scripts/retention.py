"""Quarterly clean-up of Supabase so the free plan (500 MB) never fills up (CLAUDE.md §6.2, §10).

    python scripts/retention.py            # dry run: count what would go, change nothing
    python scripts/retention.py --apply    # delete / trim

What it trims (everything the dashboard charts over time is kept):
- core.dim_comment: the comment excerpt (text) once a comment is older than 90 days. The row stays, and
  core.fact_comment_sentiment keeps every score, so sentiment history is unchanged.
- core.fact_endpoint_daily: older than 90 days, one day a week is kept (Mondays) — per-provider speed and
  price detail; the model-level price history in core.fact_model_daily is never touched.
- ops.dq_check_result, ops.data_inventory: older than 180 days.
- ops.pipeline_run_log is kept: the missed-day catch-up and the run history read it, and it is tiny.

Data removed here cannot be fetched again (the APIs return only the current state).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))

from tracker.common import load_env, pg_connect  # noqa: E402

COMMENT_DAYS = 90
ENDPOINT_DAYS = 90
OPS_DAYS = 180

RULES = [
    ("comment excerpts older than %d days" % COMMENT_DAYS,
     "SELECT count(*) FROM core.dim_comment WHERE excerpt IS NOT NULL AND published_at < now() - interval '%d days'"
     % COMMENT_DAYS,
     "UPDATE core.dim_comment SET excerpt = NULL WHERE excerpt IS NOT NULL AND published_at < now() - interval '%d days'"
     % COMMENT_DAYS),
    ("endpoint rows older than %d days, not a Monday" % ENDPOINT_DAYS,
     "SELECT count(*) FROM core.fact_endpoint_daily WHERE snapshot_date < current_date - %d "
     "AND extract(isodow FROM snapshot_date) <> 1" % ENDPOINT_DAYS,
     "DELETE FROM core.fact_endpoint_daily WHERE snapshot_date < current_date - %d "
     "AND extract(isodow FROM snapshot_date) <> 1" % ENDPOINT_DAYS),
    ("DQ results older than %d days" % OPS_DAYS,
     "SELECT count(*) FROM ops.dq_check_result WHERE checked_at < now() - interval '%d days'" % OPS_DAYS,
     "DELETE FROM ops.dq_check_result WHERE checked_at < now() - interval '%d days'" % OPS_DAYS),
    ("data-inventory snapshots older than %d days" % OPS_DAYS,
     "SELECT count(*) FROM ops.data_inventory WHERE captured_at < now() - interval '%d days'" % OPS_DAYS,
     "DELETE FROM ops.data_inventory WHERE captured_at < now() - interval '%d days'" % OPS_DAYS),
]


def db_mb(cur) -> float:
    cur.execute("SELECT pg_database_size(current_database())")
    return cur.fetchone()[0] / 1_048_576


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="really delete / trim (default: dry run)")
    args = ap.parse_args()
    load_env()
    conn = pg_connect("WRITER")
    cur = conn.cursor()
    print(f"Supabase size before: {db_mb(cur):,.1f} MB of 500 MB  ({'APPLY' if args.apply else 'dry run'})")
    total = 0
    for label, count_sql, change_sql in RULES:
        cur.execute(count_sql)
        n = cur.fetchone()[0]
        if args.apply and n:
            cur.execute(change_sql)
            n = cur.rowcount
        total += n
        print(f"  {label}: {n:,} rows {'changed' if args.apply else 'would change'}")
    conn.commit()
    if args.apply and total:
        # give the space back to the plan's quota (plain VACUUM only marks it reusable)
        conn.autocommit = True
        for t in ("core.dim_comment", "core.fact_endpoint_daily", "ops.dq_check_result", "ops.data_inventory"):
            cur.execute(f"VACUUM (FULL, ANALYZE) {t}")
    print(f"Supabase size after: {db_mb(cur):,.1f} MB")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
