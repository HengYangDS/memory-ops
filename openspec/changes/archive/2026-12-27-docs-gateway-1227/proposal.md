# Record the 12-27 gateway run, the model switch and the waiting-count check in mechanisms.md

## Why

`docs/mechanisms.md` still names the gateway's model as `dmxapi/claude-haiku-5-5` and stops
its gateway record at 2026-12-26. On 2026-12-27 the 00:30 run finished ok (459 calls, 0
failed, 5.2 yuan, waiting 384 → 3), the model changed to `claude-code-haiku-5-5` (change
`gateway-haiku-cc`, `a79c149`, archived `100a66b`) after the 12-26 failures, and the
earlier 12-26 `AI Error: 400` from Bedrock was identified as an empty-tools validation error.
The same morning the API's `pending_consolidation` and the database's waiting count matched
bank by bank (255 = 255), and the pinned hindsight-embed package set resolved for Python 3.14
with wheels only.

## What Changes

- `docs/mechanisms.md`: the gateway paragraph names the current model
  (`claude-code-haiku-5-5`); one new bullet records the 12-27 run, the model switch and the
  12-26 Bedrock cause; one sentence records that API and database waiting counts agreed on
  12-27; one sentence records the Python 3.14 resolution check of hindsight-embed's pinned set.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gateway-consolidation`: the operating record names the model the gateway actually calls.

## Impact

`docs/mechanisms.md` only.
