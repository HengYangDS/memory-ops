# Record the 12-28 gateway run in mechanisms.md

## Why

`docs/mechanisms.md` records the gateway's daily runs through 2026-12-27 and says the alias
`claude-code-haiku-5-5` "takes effect on the next 00:30 run". On 2026-12-28 the 00:30 run made
that first run on the alias and finished ok: 1152 calls, 0 failed, 15.54 yuan, 46.1 minutes,
waiting 901 → 43, no bank kept back. The record should carry this run as observed.

## What Changes

- `docs/mechanisms.md`: one new bullet after the 12-27 entry records the 12-28 00:30 run
  (model, calls, failures, cost, duration, waiting before and after, no bank kept back) and
  the local slice job's state that morning (pages slice yielded at 02:22 with 4 tickets
  waiting; 04:32 waiting for rule 9's readings).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `docs/mechanisms.md` is an operating record; `.openspec.yaml` sets `skip_specs: true`.

## Impact

`docs/mechanisms.md` only.
