## Why

A Claude Code conversation forked under a new session id copies its parent's history verbatim,
same message ids and times. The ledger holds those words once, under the parent session, and the
2026-12-29 audit reported the fork's four copied messages as missed. A message already stored
under another session is in the ledger; the audit should count it as stored.

## What Changes

- `intent/words_audit.py` `missing()`: a message is also found when the ledger holds an entry
  with the same agent, message id, timestamp and index under another session.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `.openspec.yaml` sets `skip_specs: true`.

## Impact

`intent/words_audit.py` and its tests only.
