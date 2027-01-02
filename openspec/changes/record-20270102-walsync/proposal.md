## Why

The host lost power abruptly at 22:08 on 2027-01-01, and Hindsight's pg0 database refused to start
the next morning (`PANIC: could not locate a valid checkpoint record`). It was recovered with
`pg_resetwal`, and on the owner's request the audit session added `wal_sync_method=fsync_writethrough`
to the API's database URL so the WAL is flushed to disk on macOS. The audit session asked the
memory-ops session to record this in `docs/mechanisms.md`, which owns the Hindsight operating record.

## What Changes

- `docs/mechanisms.md`: one new bullet in `## Hindsight`, after the 2026-12-29 entry, records the
  power-loss failure and recovery and the `fsync_writethrough` setting, its reason, verification,
  untested limit and fragility.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `docs/mechanisms.md` is an operating record; `.openspec.yaml` sets `skip_specs: true`.

## Impact

`docs/mechanisms.md` only.
