# Record the 12-29 gateway failure and audit fixes in mechanisms.md

## Why

`docs/mechanisms.md` records the gateway's daily runs through 2026-12-28. On 2026-12-29 the
00:30 run failed at 01:05:46: 486 calls, 0 failed, 5.3 yuan, 35.8 minutes, waiting 760 → 370;
11 banks reported `ConnectionRefusedError [Errno 61]` on `127.0.0.1:5433` and one a
`TimeoutError`. The night job had queued a page slice at 00:41:55 while the run was in
progress; its API reload restarted the API and its embedded pg0 database at 00:42:37. The
record should carry the failure, its cause and the fix, and the words-audit fixes of the same
day. `CONTRIBUTING.md` names only the `hindsight/` suites although `mise run check` also runs
the `intent/` suites.

## What Changes

- `docs/mechanisms.md`: one new bullet after the 12-28 entry records the 12-29 gateway failure,
  the night job's page-slice reloads that went with it, and the `hindsight-night.py` change
  that waits for a gateway run before a page slice (`117ca8a`).
- `docs/mechanisms.md`: the Audit bullet adds the 12-29 words-audit fixes (`1192b00`,
  `fde2bd6`, `b4f5494`).
- `CONTRIBUTING.md`: `mise run check` runs the `hindsight/` and `intent/` unit suites.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `docs/mechanisms.md` is an operating record and `CONTRIBUTING.md` a guide;
`.openspec.yaml` sets `skip_specs: true`.

## Impact

`docs/mechanisms.md` and `CONTRIBUTING.md` only.
