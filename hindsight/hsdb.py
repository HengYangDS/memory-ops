"""Read-only SQL against Hindsight's own database, for the audits in this folder.

The database URL is taken from the environment of the running Hindsight API (the process listening
on port 9077) and
passed only to a child interpreter of the installed hindsight-embed tool, which opens a read-only
transaction. Nothing
is printed but the query's rows. Moved here on 2026-11-29 from
`handoffs/2026-11-22-hindsight-memory/bench.py`, so the
daily audits no longer depend on a handoff folder.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

PY = os.path.expanduser("~/Library/Application Support/uv/tools/hindsight-embed/bin/python")
API_PORT = "9077"
CHILD = """import asyncio, os, json
async def m():
    import asyncpg
    from hindsight_api.pg0 import resolve_database_url as r
    u = os.environ['HINDSIGHT_API_DATABASE_URL']
    u = await r(u) if asyncio.iscoroutinefunction(r) else r(u)
    c = await asyncpg.connect(u, timeout=20)
    try:
        await c.execute('SET default_transaction_read_only=on')
        rows = await c.fetch(os.environ['SQL'])
        print(json.dumps([dict(x) for x in rows], default=str))
    finally:
        await c.close()
asyncio.run(m())
"""


def db(sql: str) -> list[dict]:
    """Run one read-only query and return its rows; exit with a short reason when the read fails."""
    pids = subprocess.run(
        ["lsof", "-tiTCP:" + API_PORT, "-sTCP:LISTEN"], capture_output=True, text=True
    ).stdout.split()
    if not pids:
        sys.exit(f"database read failed: no Hindsight API listening on port {API_PORT}")
    env_line = subprocess.run(["ps", "eww", "-p", pids[0]], capture_output=True, text=True).stdout
    url = next(
        (
            t.split("=", 1)[1]
            for t in env_line.split()
            if t.startswith("HINDSIGHT_API_DATABASE_URL=")
        ),
        None,
    )
    if not url:
        sys.exit("database read failed: the API process has no HINDSIGHT_API_DATABASE_URL")
    # -I keeps the caller's cwd off the child's sys.path: a file named like a stdlib module there
    # shadows the real one.
    p = subprocess.run(
        [PY, "-I", "-W", "ignore", "-c", CHILD],
        capture_output=True,
        text=True,
        timeout=180,
        env=dict(os.environ, HINDSIGHT_API_DATABASE_URL=url, SQL=sql),
    )
    if not p.stdout.strip():
        sys.exit("database read failed: " + p.stderr[-300:])
    return json.loads(p.stdout)
