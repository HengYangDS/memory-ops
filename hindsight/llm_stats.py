"""Daily snapshot of consolidation and reflect output-token use, kept beyond llm_requests' ~24
hours.

Hindsight's llm_requests table keeps about one day of rows, so a week's cap rate, and a week's
slowest request, can only be seen from daily snapshots. Each run reads the last 24 hours through
hsdb.db, replaces today's rows in the CSV (so a run later in the same day supersedes an earlier
one), prunes rows older than KEEP_DAYS, prints today's rows, and prints one judgement line when
the 7-day cap rate is above 1.0% over at least 300 calls: then the consolidation loop is back on
this Mac and the replay in ~/projects/handoffs/2026-12-07-hindsight-carry should run again.
Silent otherwise. The `slow` column counts requests at or over the 300 s wall timeout, so the
reflect question of RETRO-20261211 Phase 3 can be answered a week later without the table.

A scope with no calls gets a row of zeros, so a quiet day is recorded, not missing. When the last
STALL_HOURS hold no consolidation call while facts older than that still wait, consolidation has
stalled: the run exits 1 with that reason, which the daily audit reports. 12-19: the night job could
not start ETHOS for 27.9 hours and nothing reported it; over 2026-11-23 to 12-19 its longest gap
between two consolidation slices otherwise was 3.9 hours.

The judgement line and its 24-hour retention reason were set by the Hindsight daily-audit
session on 2026-12-11. tool-survey on 2026-12-11 found no installed skill or CLI covering a
dated snapshot of Hindsight's request log.
"""

from __future__ import annotations

import csv
import importlib.util
import os
import pathlib
import sys
import tempfile
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsdb  # noqa: E402  (read-only SQL against Hindsight's own database)

HERE = pathlib.Path(__file__).resolve().parent


CAP = 8192
SLOW_MS = 300_000  # the 300 s reflect wall default RETRO-20261211 Phase 3 asks about
FIELDS = ["date", "scope", "calls", "errors", "at_cap", "max_output", "slow", "max_ms"]
KEEP_DAYS = 14
WINDOW_DAYS = 7
RATE = 0.010  # 1.0% of calls at the output cap
MIN_CALLS = 300
STATS = os.path.expanduser("~/projects/handoffs/2026-12-07-hindsight-carry/stats.csv")
REPLAY = "~/projects/handoffs/2026-12-07-hindsight-carry/replay_variants.py"
SCOPES = ("consolidation", "reflect")
STALL_HOURS = 6  # 1.5 times the longest gap between slices from 11-23 to 12-19 (3.9 h)

SQL = f"""
SELECT scope,
       count(*) AS n,
       count(*) FILTER (WHERE status = 'error') AS err,
       count(*) FILTER (WHERE coalesce(output_tokens, 0) >= {CAP}) AS at_cap,
       coalesce(max(output_tokens), 0) AS mx,
       count(*) FILTER (WHERE coalesce(duration_ms, 0) >= {SLOW_MS}) AS slow,
       coalesce(max(duration_ms), 0) AS mx_ms
FROM public.llm_requests
WHERE scope IN ({", ".join(f"'{s}'" for s in SCOPES)}) AND started_at > now() - interval '24 hours'
GROUP BY scope
"""
# Consolidation calls in the last STALL_HOURS, and the facts written before them that Hindsight's
# consolidator still has to fold into observations (its `pending`: world and experience facts,
# memories/pg/counts.py `consolidation_freshness`).
STALL_SQL = f"""
SELECT (SELECT count(*) FROM public.llm_requests
        WHERE scope = 'consolidation'
          AND started_at > now() - interval '{STALL_HOURS} hours') AS calls,
       (SELECT count(*) FROM public.memory_units
        WHERE fact_type IN ('world', 'experience') AND consolidated_at IS NULL
          AND consolidation_failed_at IS NULL
          AND created_at < now() - interval '{STALL_HOURS} hours') AS waiting
"""


def day_rows(found: list[dict], today: date) -> list[dict]:
    """Today's row for every scope in SCOPES, zeros where the query found no call."""
    by_scope = {r["scope"]: r for r in found}
    zero = {"n": 0, "err": 0, "at_cap": 0, "mx": 0, "slow": 0, "mx_ms": 0}
    return [
        {
            "date": today.isoformat(),
            "scope": s,
            "calls": r["n"],
            "errors": r["err"],
            "at_cap": r["at_cap"],
            "max_output": r["mx"],
            "slow": r["slow"],
            "max_ms": r["mx_ms"],
        }
        for s in SCOPES
        for r in [by_scope.get(s, zero)]
    ]


def gateway_held() -> bool:
    """Whether the slice job's own hold rule says the gateway holds consolidation now
    (D-240). The rule and the state path live in hindsight-night.py and its config."""
    spec = importlib.util.spec_from_file_location("hindsight_night", HERE / "hindsight-night.py")
    if spec is None or spec.loader is None:
        return False
    night = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(night)
    cfg = night.load(str(HERE / "hindsight-night.toml"))
    return night.gateway_state(cfg, time.time())[0]


def stall(calls: int, waiting: int, held: bool = False) -> str | None:
    """The reason to exit 1 when the last STALL_HOURS hold no consolidation call while
    older facts wait, unless the gateway holds consolidation."""
    if calls or not waiting or held:
        return None
    return (
        f"consolidation stalled: no consolidation call in {STALL_HOURS} h "
        f"while {waiting} world/experience facts"
        f" written before then wait; read the log of launchd job io.local.hindsight-night"
    )


def merge(existing: list[dict], fresh: list[dict], today: date) -> list[dict]:
    """Replace today's rows for the scopes in `fresh`, keep the rest of the last KEEP_DAYS."""
    cutoff = (today - timedelta(days=KEEP_DAYS - 1)).isoformat()
    replaced = {(r["date"], r["scope"]) for r in fresh}
    kept = [r for r in existing if r["date"] >= cutoff and (r["date"], r["scope"]) not in replaced]
    return sorted(kept + fresh, key=lambda r: (r["date"], r["scope"]))


def judgement(rows: list[dict], today: date) -> str | None:
    """One line when the last WINDOW_DAYS show a cap rate above RATE over at least
    MIN_CALLS calls."""
    start = (today - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    window = [r for r in rows if r["date"] >= start]
    calls = sum(int(r["calls"]) for r in window)
    at_cap = sum(int(r["at_cap"]) for r in window)
    if calls < MIN_CALLS or at_cap * 100 <= calls:
        return None
    return (
        f"判定线：近 {WINDOW_DAYS} 天 consolidation/reflect 输出到 {CAP} 的 {at_cap} 次，"
        f"占 {calls} 次调用的 {at_cap / calls:.2%}，超过 1.0%：重跑 {REPLAY}"
    )


def read(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f)]


def write(path: str, rows: list[dict]) -> None:
    """Replace the file atomically so a reader never sees a partial row set."""
    directory = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".stats.", suffix=".csv")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main() -> None:
    today = date.today()
    fresh = day_rows(hsdb.db(SQL), today)
    rows = merge(read(STATS), fresh, today)
    write(STATS, rows)
    for r in fresh:
        print(
            f"{r['date']} {r['scope']}：{r['calls']} 次调用，{r['errors']} 错，"
            f"{r['at_cap']} 次到 {CAP}，最大 {r['max_output']}"
        )
    line = judgement(rows, today)
    if line:
        print(line)
    reason = stall(**{k: int(v) for k, v in hsdb.db(STALL_SQL)[0].items()}, held=gateway_held())
    if reason:
        sys.exit(reason)


if __name__ == "__main__":
    main()
