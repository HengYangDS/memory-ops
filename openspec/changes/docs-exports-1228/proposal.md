# Record the early deletion of the pre-clearing Hindsight exports in mechanisms.md

## Why

`docs/mechanisms.md` lists as an open item that `~/.local/state/hindsight-gateway-20261224/`
holds memory text and is to be deleted on 2026-12-31. On 2026-12-28 the one-time scheduled
task `hindsight-gateway-exports-20261231` was run by hand at 10:42; it deleted the directory
(161 MB: `export/` with 21 zip entries, `backup.log` and three `clear*.log`) and reported it.
The task entry was then removed from the scheduled-task registry, and its leftover folder
was removed at 11:58. The open item is now closed and the record should say so.

## What Changes

- `docs/mechanisms.md`: the Open items bullet about the exports directory is replaced by a
  statement that the directory was deleted on 2026-12-28 (by the one-time task run by hand)
  and the task removed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `docs/mechanisms.md` is an operating record; `.openspec.yaml` sets `skip_specs: true`.

## Impact

`docs/mechanisms.md` only.
