"""Daily read-only audit: did the owner's words reach the ledger, and did it reach each agent?

It reads the Claude Code, Codex and Hermes conversations written in the last DAYS days with
symphron's own extractors and looks up each typed message and control answer older than GRACE_HOURS
in symphron's ledgers. Younger ones may still wait for their turn to end. The grace also covers what
the product does not report itself: a conversation whose first read failed and that never had
another turn. Codex and Hermes do not say who wrote a message, so there every message sent as the
user's counts. A Codex sub-agent's log is left out: its messages are the parent agent's.

A conversation in scope with a prompt since COVERED_SINCE must also have had a delivery.

It also names each item in force that carries no path and is not in EVERY_PROJECT: such an item is
sent to every conversation, which its writer may not have meant, and each item in force whose
absolute path no longer exists, such as one left behind by a renamed or deleted folder. And it names
each private Hermes chat that no record serves, by its source and never by its id.

Prints counts, item ids, session id prefixes and folders, never a message. Exit 0 when nothing is
found, 2 when a message in a record's scope is not stored, a conversation in scope had no delivery
or cannot be read, a private chat is not served, an item has no path or names a path that is gone,
or no typed message is found at all: then the audit itself no longer sees them. Messages typed
outside every scope, or in any other conversation without a folder, are counted, not flagged:
the owner decides what a record covers.
A conversation in a temporary folder or in a skills-audit run directory is a test harness's run,
not the owner's words, and is left out.

Run it with symphron's own interpreter, since the extractor is a package function:
    "$(dirname "$(readlink -f ~/.local/bin/symphron)")/python" -I words_audit.py [days=3]
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from collections import Counter
from contextlib import suppress
from itertools import chain
from pathlib import Path

GRACE_HOURS = 24
OWN = ("own", "control")
# From here on every agent is covered: symphron 0.9.0, the first to serve Hermes, was installed just
# before. Older Codex and Hermes messages were read in by hand.
COVERED_SINCE = "2026-12-23T14:10:00"
LARGEST = 10**9  # bytes; reading a larger log would take the time the whole audit has
# Read one by one on 2026-12-23 and meant for every project; check a new one before adding it.
EVERY_PROJECT = frozenset(
    {
        "C-2",
        "C-19",
        "R-15",
        "R-54",
        "R-68",
        "G-18",
        "D-244",
        "D-245",
        "D-246",
        "C-40",
        "C-41",
        "G-20",
        "C-44",
        "C-45",
        "C-46",
        "D-249",
        "C-47",
        "C-48",
    }
)
# `question` is left out: the ledger stores it with secrets redacted, so it need not match.
KEYS = ("agent", "session", "message_id", "timestamp", "index")


def key(fields: dict) -> tuple:
    return tuple(fields.get(name) for name in KEYS)


class TooLarge(Exception):
    """A log that is not read, so that it is reported instead of stopping the audit."""


class Damaged(Exception):
    """A log with lines that cannot be read: a message on one of them would go unnoticed."""


def typed(messages: list[dict], since: str, until: str) -> list[dict]:
    """The owner's messages and control answers from the window, as far as the client states it."""
    return [
        m
        for m in messages
        if since <= m["timestamp"] < until
        and (m["source"] in OWN or (m["source"] == "pending" and m["agent"] != "claude-code"))
    ]


def prompted(message: dict) -> bool:
    """Whether the message was a prompt after COVERED_SINCE; Codex goes on with a goal by itself."""
    goal = "goal" in (message.get("evidence") or "").split(";")[0]
    return message["timestamp"] >= COVERED_SINCE and message["source"] != "control" and not goal


def first_cwd(transcript: Path) -> str | None:
    """The folder the conversation started in; the hook sees the folder of each turn instead."""
    with transcript.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if '"cwd"' in line:
                try:
                    row = json.loads(line)
                    return row.get("cwd") or (row.get("payload") or {}).get("cwd")
                except ValueError:
                    continue
    return None


def unscoped(items: list[dict]) -> list[str]:
    """The items in force that reach every conversation without having been accepted for that."""
    return [
        f"UNSCOPED  {item['id']} ({item['level']}) has no path"
        for item in items
        if item["state"] == "active" and not item["applies"] and item["id"] not in EVERY_PROJECT
    ]


def deadpaths(items: list[dict]) -> list[str]:
    """The items in force whose absolute path no longer exists: a renamed or deleted folder."""
    return [
        f"DEADPATH  {item['id']} ({item['level']}): {pattern} does not exist"
        for item in items
        if item["state"] == "active"
        for pattern in (item["applies"] or [])
        if pattern.startswith("/") and not Path(pattern.split("*", 1)[0].split("?", 1)[0]).exists()
    ]


def unserved(chats: list[tuple[str, int, bool]], records: list[dict]) -> list[str]:
    """The private Hermes chats whose messages stay out of every record in force."""
    named = {chat for record in records for chat in record["chats"]}

    def line(chat: str, why: str) -> str:
        return f"UNSERVED  a private Hermes chat on {chat.split(':')[0]}: {why}"

    return [
        line(chat, f"{count} messages typed, in no record")
        for chat, count, has_person in chats
        if chat not in named or not has_person
    ] + [
        line(chat, "a record names it, but it is not found in Hermes's store")
        for chat in sorted(named - {chat for chat, *_ in chats})
    ]


def items_of(record: str) -> list[dict]:
    command = ["symphron", "item", "list", "--record", record, "--json"]
    run = subprocess.run(command, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(run.stdout)["items"]


def written_since(paths, since: float) -> list[Path]:
    """Listed at once: a conversation may be deleted while an earlier one is being read."""
    found = []
    for path in sorted(paths):
        with suppress(FileNotFoundError):
            if path.stat().st_mtime >= since:
                found.append(path)
    return found


def claude_code(home: Path, since: float, extract):
    for path in written_since((home / ".claude/projects").glob("*/*.jsonl"), since):
        yield (
            "claude-code",
            path.stem,
            lambda p=path: first_cwd(p),
            lambda p=path: extract(p),
        )


def codex(home: Path, since: float, extract):
    def read(path: Path):
        if path.stat().st_size > LARGEST:
            raise TooLarge
        with path.open(encoding="utf-8") as log:
            header = json.loads(log.readline())["payload"]
        # a sub-agent's log names its parent here
        return [] if header.get("session_id", header["id"]) != header["id"] else extract(path)

    for folder in ("sessions", "archived_sessions"):
        for path in written_since((home / ".codex" / folder).rglob("rollout-*.jsonl"), since):
            name = path.stem[-36:]
            yield "codex", name, lambda p=path: first_cwd(p), lambda p=path: read(p)


def hermes(home: Path, since: float, extract):
    store = home / ".hermes/state.db"
    if not store.exists():
        return
    recent = "select session_id from messages where role = 'user' and timestamp >= ?"
    with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as open_store:
        found = open_store.execute(
            f"select id, cwd from sessions where id in ({recent}) order by started_at",
            (since,),
        ).fetchall()
    for name, cwd in found:
        yield "hermes", name, lambda c=cwd: c, lambda n=name: extract(store, n)


def harness_run(cwd: str | None) -> bool:
    """A conversation in a temporary folder or in a skills-audit run directory is a test
    harness's run: Codex and Hermes do not say who wrote a message, so a harness prompt there
    would count as typed unless it is left out."""
    if not cwd:
        return False
    path = Path(cwd).resolve()
    roots = (Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve())
    return any(path.is_relative_to(root) for root in roots) or "skills-audit" in path.parts


def missing(messages: list[dict], stored: Counter) -> int:
    """How many messages the ledger does not hold: by their own key, by the same message under
    another session (a forked conversation copies its parent's history), or, for a Codex message
    stored before symphron 0.10.2 under its completed item's id, by that id."""
    by_id = Counter()
    across = Counter()
    for k, n in stored.items():
        by_id[(k[0], k[1], k[2], k[4])] += n
        if k[2] is not None:
            across[(k[0], k[2], k[3], k[4])] += n
    left, count = Counter(stored), 0
    for m in messages:
        k = key(m)
        if left[k]:
            left[k] -= 1
            by_id[(k[0], k[1], k[2], k[4])] -= 1
            if k[2] is not None:
                across[(k[0], k[2], k[3], k[4])] -= 1
            continue
        alias = (m.get("agent"), m.get("session"), m.get("completed_id"), m.get("index"))
        if m.get("completed_id") and by_id[alias]:
            by_id[alias] -= 1
            continue
        other = (m.get("agent"), m.get("message_id"), m.get("timestamp"), m.get("index"))
        if m.get("message_id") is not None and across[other]:
            across[other] -= 1
            continue
        count += 1
    return count


def audit(conversations, serves, stored: Counter, delivered: set, since: str, until: str):
    """(problem lines, typed messages in scope, typed outside by folder, conversations read)."""
    problems, inside, outside, read = [], 0, Counter(), 0
    for agent, session, folder, messages_of in conversations:
        name = f"{agent} {session.removeprefix('local-')[:13]}"
        try:
            messages = typed(messages_of(), since, until)
            cwd = folder() if messages else None
            served = bool(messages) and serves(session, cwd)
        except Exception as error:  # any refusal means unread, never zero messages
            problems.append(f"UNREAD  {name}: {type(error).__name__}")
            continue
        read += 1
        if not messages:
            continue
        if harness_run(cwd):
            continue
        if not served:
            outside[cwd or f"{agent} without a folder"] += len(messages)
            continue
        inside += len(messages)
        # counted, since the answers of one Hermes form share a key
        if missed := missing(messages, stored):
            problems.append(f"MISSED  {name} in {cwd}: {missed} of {len(messages)}")
        if session not in delivered and any(map(prompted, messages)):
            problems.append(f"UNDELIVERED  {name} in {cwd}: no projection was ever sent to it")
    return problems, inside, outside, read


def symphron_api():
    """The symphron names the audit calls; one import point so a test catches a renamed export."""
    from symphron.extraction import (
        extract_claude_code,
        extract_codex,
        hermes_chat,
        hermes_chats,
        read_hermes,
    )
    from symphron.record.config import records, serving
    from symphron.record.record import committed_entries

    return (
        extract_claude_code,
        extract_codex,
        hermes_chat,
        hermes_chats,
        read_hermes,
        records,
        serving,
        committed_entries,
    )


def main() -> int:
    (
        extract_claude_code,
        extract_codex,
        hermes_chat,
        hermes_chats,
        read_hermes,
        records,
        serving,
        committed_entries,
    ) = symphron_api()

    now = dt.datetime.now(dt.UTC)
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    since = now - dt.timedelta(days=days)
    until = now - dt.timedelta(hours=GRACE_HOURS)
    today = dt.date.today()
    try:
        declared = records(Path.home() / ".config/symphron", today)
    except Exception as error:  # its text may hold the id of a chat
        print(f"UNREAD  symphron's configuration: {type(error).__name__}")
        return 2
    in_force = [record for record in declared if record["until"] >= today]
    stored = Counter(
        key(entry)
        for record in declared
        for _, entry in committed_entries(record["ledgers"] / "words.jsonl")[0]
    )
    delivered = {
        json.loads(line)["session"]
        for record in declared
        if (sent := record["ledgers"] / "deliveries.jsonl").exists()  # made at the first delivery
        for line in sent.read_text(encoding="utf-8").splitlines()
    }
    recent = since.timestamp()
    covered = max(recent, dt.datetime.fromisoformat(COVERED_SINCE + "+00:00").timestamp())

    def rows(extract):
        def read(*where):
            found = extract(*where)
            if found.unreadable_lines:
                raise Damaged
            return [vars(m) for m in found.messages]

        return read

    home = Path.home()
    store = home / ".hermes/state.db"

    def serves(session: str, cwd: str | None) -> bool:
        if serving(declared, session, cwd, today):
            return True
        chat = None if cwd or not store.exists() else hermes_chat(store, session)
        return any(chat in record["chats"] for record in in_force)

    problems, inside, outside, read = audit(
        chain(
            claude_code(home, recent, rows(extract_claude_code)),
            codex(home, covered, rows(extract_codex)),
            hermes(home, covered, rows(read_hermes)),
        ),
        serves,
        stored,
        delivered,
        since.isoformat(),
        until.isoformat(),
    )
    try:
        problems += unserved(hermes_chats(store) if store.exists() else [], in_force)
    except Exception as error:  # what was found so far is still reported
        problems.append(f"UNREAD  the private Hermes chats: {type(error).__name__}")
    for record in declared:
        if record["scope"]:  # one that names conversations only reaches no other
            items = items_of(record["name"])
            problems += unscoped(items) + deadpaths(items)
    if read and not inside and not outside:
        problems.append("NONE  no typed message found; check the audit before trusting it")
    total = inside + sum(outside.values())
    print(
        f"typed {total} in {read} conversations, {days} days to {GRACE_HOURS} h ago; "
        f"in scope {inside}, outside every record {total - inside}"
    )
    for folder, count in outside.most_common(5):
        print(f"OUTSIDE  {count} in {folder}")
    print("\n".join(problems) or "OK  all in scope is stored and served, every item has its paths")
    return 2 if problems else 0


if __name__ == "__main__":
    os.nice(10)
    sys.exit(main())
