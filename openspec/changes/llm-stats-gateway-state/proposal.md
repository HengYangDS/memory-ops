# Follow gateway_state in llm_stats

## Why

`hindsight-night.py` replaced `gateway_holds(cfg, now_ts)` with `gateway_state(cfg, now_ts)`
returning `(holds consolidation, running)` in `117ca8a` (Change `night-pages-wait-gateway`), but
`llm_stats.gateway_held()` still calls `night.gateway_holds(cfg, time.time())`. Its unit test uses
a stub that defines `gateway_holds`, so `mise run check` passed; the real call fails with
`AttributeError` at the 12-30 09:17 daily audit.

## What Changes

- `hindsight/llm_stats.py`: `gateway_held()` calls `night.gateway_state(cfg, time.time())[0]`.
- `hindsight/test_llm_stats.py`: the stub in `test_gateway_held_delegates_to_the_slice_jobs_rule_and_state`
  defines `gateway_state` returning `(ok, False)`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Bug fix; `skip_specs: true`.

## Impact

`hindsight/llm_stats.py`, `hindsight/test_llm_stats.py`.
