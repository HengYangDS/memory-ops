"""Daily date audit for Hindsight conversation memory (read-only). Owner:
the 软件供应链 session's daily check.

Measures, per bank, for conversation chunks created in the last N hours, how far each chunk's stored
date
(`mentioned_at`) lags the newest timestamp of its own turn lines; and the validator's activity in
the API log. Catches the
class of defect where a stand-in timestamp makes most memory misdated while everything looks normal.

Exit 0 and one line per bank when healthy; exit 2 when any bank has more than THRESHOLD of its
recent chunks lagging by
more than one day, or when retains happened but the validator logged no move and no hourly count (it
may be dead).
Prints counts only, never memory content.

Usage: python3 -I date_audit.py [hours=24]

Note: the window counts chunks by creation time and is clipped to start no earlier than 2026-11-25
15:47:18 CST, when the
tightened validator went live; chunks written before then are misdated by construction (the 11-26
09:19 run flagged them).
"""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hsdb  # noqa: E402  (read-only SQL against Hindsight's own database)

LOG = os.path.expanduser("~/.hindsight/profiles/coding-agent.log")
THRESHOLD = 0.05


def main() -> int:
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    # Never reach back before the validator went live: those chunks are misdated by construction
    # (11-26 09:19 audit
    # reported LAG for exactly that reason).
    live = datetime(2026, 11, 25, 15, 47, 18)
    hours = min(hours, max(1, int((datetime.now() - live).total_seconds() // 3600)))
    rows = hsdb.db(f"""
        SELECT u.bank_id,
               to_char(u.mentioned_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS') AS stored_utc,
               (SELECT max(m[1]) FROM regexp_matches(u.text,
                   '"timestamp":\\s*"(20[0-9]{{2}}-[0-9]{{2}}-[0-9]{{2}}T[0-9:]{{8}})', 'g') AS m)
               AS newest_turn_utc
        FROM public.memory_units u
        WHERE u.fact_type IN ('world', 'experience') AND u.document_id LIKE 'conversation:%'
          AND u.created_at > now() - interval '{hours} hours'""")
    banks: dict[str, list[float]] = {}
    for r in rows:
        if not r.get("newest_turn_utc") or not r.get("stored_utc"):
            continue
        turn = datetime.fromisoformat(r["newest_turn_utc"])
        stored = datetime.fromisoformat(r["stored_utc"])
        banks.setdefault(r["bank_id"], []).append((turn - stored).total_seconds() / 86400)
    bad = False
    for bank, lags in sorted(banks.items()):
        lags.sort()
        late = sum(1 for x in lags if x > 1) / len(lags)
        flag = late > THRESHOLD
        bad |= flag
        print(
            f"{'LAG ' if flag else 'ok  '}{bank}: {len(lags)} chunks, "
            f"{late:.0%} dated >1 day before their newest turn, "
            f"median lag {lags[len(lags) // 2]:.2f} d"
        )
    since = datetime.now() - timedelta(hours=hours)
    moved = counts = retains = 0
    try:
        for line in open(LOG, errors="replace"):
            m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
            if not m or datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") < since:
                continue
            moved += "hs_turn_time: re-dated" in line
            counts += "hs_turn_time: hourly counts" in line
            retains += "[BATCH_RETAIN_TASK] Starting" in line
    except OSError:
        print("log not readable:", LOG)
    dead = retains > 0 and moved == 0 and counts == 0
    bad |= dead
    print(
        f"{'DEAD' if dead else 'ok  '} validator: {moved} re-dating lines, "
        f"{counts} hourly counts, {retains} retains in {hours} h"
    )
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
