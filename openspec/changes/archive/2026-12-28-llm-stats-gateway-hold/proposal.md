## Why

Since the daily gateway job took over consolidation (D-240, 2026-12-24), the local slice job
queues no consolidation slice while the gateway's state file says it holds consolidation for 26
hours. `hindsight/llm_stats.py` still treats "no consolidation call in 6 hours while older facts
wait" as a stall, so on 2026-12-28, four hours after a healthy gateway run, the daily audit
reported a false stall and sent it to the 工具链管理 session.

## What Changes

- `hindsight/llm_stats.py` asks the same hold rule the slice job uses (`gateway_holds` in
  `hindsight-night.py`) before it reports a stall: while the gateway holds consolidation, waiting
  facts are expected, not a stall.
- Unit tests cover the held and unheld cases.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gateway-consolidation`: the daily usage audit honours the gateway hold when it judges a stall.

## Impact

`hindsight/llm_stats.py`, `hindsight/test_llm_stats.py`. No change to Hindsight, the gateway or
the slice job.
