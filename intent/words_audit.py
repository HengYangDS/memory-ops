"""Daily read-only audit: did every message the owner typed in Claude Code reach the ledger?

It reads the conversations written in the last DAYS days with symphron's own extractor and looks up
each typed message and control answer older than GRACE_HOURS in symphron's ledgers. Younger ones may
still wait for their turn to end. The grace also covers what the product does not report itself: a
conversation whose first read failed and that never had another turn.

Prints counts, session id prefixes and folders, never a message. Exit 0 when nothing is missed, 2
when a message in a record's scope is not stored, a conversation cannot be read, or no typed message
is found at all, which means the audit itself no longer sees them. Messages typed outside every
scope are counted, not flagged: the owner decides what a record covers. Codex and Hermes are not
read yet.

Run it with symphron's own interpreter, since the extractor is a package function:
    "$(dirname "$(readlink -f ~/.local/bin/symphron)")/python" -I words_audit.py [days=3]
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from collections import Counter
from pathlib import Path

GRACE_HOURS = 24
OWN = ("own", "control")
# `question` is left out: the ledger stores it with secrets redacted, so it need not match.
KEYS = ("agent", "session", "message_id", "timestamp", "index")


def key(fields: dict) -> tuple:
    return tuple(fields.get(name) for name in KEYS)


def typed(messages: list[dict], since: str, until: str) -> list[dict]:
    """The owner's own messages and control answers from the window."""
    return [m for m in messages if m["source"] in OWN and since <= m["timestamp"] < until]


def first_cwd(transcript: Path) -> str | None:
    """The folder the conversation started in; the hook sees the folder of each turn instead."""
    with transcript.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if '"cwd"' in line:
                try:
                    return json.loads(line).get("cwd")
                except ValueError:
                    continue
    return None


def audit(transcripts, extract, serves, stored: set, since: str, until: str):
    """(problem lines, typed messages in scope, typed outside by folder, conversations read)."""
    problems, inside, outside, read = [], 0, Counter(), 0
    for transcript in transcripts:
        try:
            messages = typed(extract(transcript), since, until)
        except Exception as error:  # any refusal means unread, never zero messages
            problems.append(f"UNREAD  {transcript.stem[:8]}: {type(error).__name__}")
            continue
        read += 1
        if not messages:
            continue
        cwd = first_cwd(transcript)
        if not serves(transcript.stem, cwd):
            outside[cwd or "?"] += len(messages)
            continue
        inside += len(messages)
        if missed := sum(key(m) not in stored for m in messages):
            problems.append(f"MISSED  {transcript.stem[:8]} in {cwd}: {missed} of {len(messages)}")
    return problems, inside, outside, read


def main() -> int:
    from symphron.extraction import extract_claude_code
    from symphron.record.config import records, serving
    from symphron.record.record import committed_entries

    now = dt.datetime.now(dt.UTC)
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    since = now - dt.timedelta(days=days)
    until = now - dt.timedelta(hours=GRACE_HOURS)
    declared = records(Path.home() / ".config/symphron", dt.date.today())
    stored = {
        key(entry)
        for record in declared
        for _, entry in committed_entries(record["ledgers"] / "words.jsonl")[0]
    }
    transcripts = sorted(
        path
        for path in (Path.home() / ".claude/projects").glob("*/*.jsonl")
        if path.stat().st_mtime >= since.timestamp()
    )
    problems, inside, outside, read = audit(
        transcripts,
        lambda path: [vars(m) for m in extract_claude_code(path).messages],
        lambda session, cwd: bool(cwd) and serving(declared, session, cwd, dt.date.today()),
        stored,
        since.isoformat(),
        until.isoformat(),
    )
    if read and not inside and not outside:
        problems.append("NONE  no typed message found; check the audit before trusting it")
    total = inside + sum(outside.values())
    print(
        f"typed {total} in {read} conversations, {days} days to {GRACE_HOURS} h ago; "
        f"in scope {inside}, outside every record {total - inside}"
    )
    for folder, count in outside.most_common(5):
        print(f"OUTSIDE  {count} in {folder}")
    print("\n".join(problems) or "OK  every message in scope is stored")
    return 2 if problems else 0


if __name__ == "__main__":
    os.nice(10)
    sys.exit(main())
