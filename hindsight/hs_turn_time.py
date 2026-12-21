"""Date each conversation retain by the turns it carries, not by the session's first turn.

A Hindsight OperationValidatorExtension (the documented extension point; no vendor code is changed).
Coding-agent
plugins write a session as one `conversation:<id>` document and send every write-back, appends
included, with the
session's first-turn time as the item timestamp (vectorize-io/hindsight#5210). In `chunks`
extraction mode each new chunk
is stored with that date, so a chunk written today about today's turns is dated the day the session
started, and recall's
recency ranking cannot tell new from old. Each turn line in the content already carries its own
`"timestamp"`.

This validator moves an item's `event_date` forward to the newest timestamp of its own turn lines. A
turn line is a whole
line that parses as a JSON object with a string `role` and a `timestamp`; timestamps quoted inside a
turn's content (pasted
logs, tool output) are not read. It never moves a date backward, never sets one later than now plus
a small slack, leaves
items without turn lines unchanged, and never rejects. Every call adds to counters logged once per
hour, so a validator
that stopped working shows as seen > 0 with moved = 0 rather than as silence.

Stopgap: remove when the plugin sends per-message times or the server derives them per chunk
(#5210); the daily audit
(`date_audit.py`) shows whether stored dates still lag their own turns.

Load (launchd environment of the API process; the worker runs in it):
  PYTHONPATH=<this folder>
  HINDSIGHT_API_OPERATION_VALIDATOR_EXTENSION=hs_turn_time:TurnTimeValidator
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime, timedelta

from hindsight_api.extensions.operation_validator import (
    OperationValidatorExtension,
    ValidationResult,
)

log = logging.getLogger(__name__)

MIN_SHIFT = timedelta(seconds=60)
FUTURE_SLACK = timedelta(minutes=5)
REPORT_EVERY_S = 3600


def _parse(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def newest_turn_time(content: str) -> datetime | None:
    """Newest `timestamp` among the content's turn lines (whole JSON lines with a string `role`)."""
    newest = None
    for line in (content or "").splitlines():
        line = line.strip()
        if not (line.startswith("{") and line.endswith("}")):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("role"), str):
            continue
        dt = _parse(obj.get("timestamp"))
        if dt is not None and (newest is None or dt > newest):
            newest = dt
    return newest


def redate(item: dict, now: datetime | None = None) -> tuple[dict | None, str]:
    """(item with `event_date` moved to its newest turn time, or None to keep it as sent;
    the reason)."""
    if "event_date" in item and item["event_date"] is None:  # the caller said "no date"
        return None, "no_date"
    newest = newest_turn_time(item.get("content") or "")
    if newest is None:
        return None, "no_turns"
    now = now or datetime.now(UTC)
    if newest > now + FUTURE_SLACK:
        return None, "future"
    sent = _parse(item.get("event_date"))
    if sent is not None and newest - sent < MIN_SHIFT:
        return None, "current"
    out = dict(item)
    out["event_date"] = newest.isoformat()
    return out, "moved"


class TurnTimeValidator(OperationValidatorExtension):
    def __init__(self, config: dict[str, str]):
        super().__init__(config)
        self._counts = {
            "seen": 0,
            "moved": 0,
            "no_turns": 0,
            "current": 0,
            "future": 0,
            "no_date": 0,
            "errors": 0,
        }
        self._since = time.time()

    def _tally(self, reason: str, n: int = 1) -> None:
        self._counts["seen" if reason == "seen" else reason] += n
        if time.time() - self._since >= REPORT_EVERY_S:
            log.info("hs_turn_time: hourly counts %s", json.dumps(self._counts, sort_keys=True))
            self._counts = dict.fromkeys(self._counts, 0)
            self._since = time.time()

    async def validate_retain(self, ctx) -> ValidationResult:
        try:
            changed, contents = 0, []
            for item in ctx.contents:
                new, reason = redate(item)
                self._tally("seen")
                self._tally(reason)
                contents.append(new if new is not None else item)
                changed += new is not None
            if not changed:
                return ValidationResult.accept()
            log.info(
                "hs_turn_time: re-dated %d of %d retain items in bank %s",
                changed,
                len(contents),
                ctx.bank_id,
            )
            return ValidationResult.accept_with(contents=contents)
        except Exception:  # noqa: BLE001 - never block a retain over dating
            self._counts["errors"] += 1
            log.exception("hs_turn_time: left the retain unchanged")
            return ValidationResult.accept()

    async def validate_recall(self, ctx) -> ValidationResult:
        return ValidationResult.accept()

    async def validate_reflect(self, ctx) -> ValidationResult:
        return ValidationResult.accept()
