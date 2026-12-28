# Design

## Context

`llm_stats.py` exits 1 when the last six hours hold no consolidation call in `llm_requests`
while `memory_units` still has world/experience facts written before that window and not yet
consolidated. Since 2026-12-24 the gateway job consolidates once a day at 00:30 and an ok run
holds consolidation for 26 hours (`hindsight-night.py`'s `gateway_holds`). Facts written after
the gateway run are then expected to wait until the next one, and the stall check fires on them.

## Goals / Non-Goals

Goals: the stall check agrees with the slice job's own hold rule, with one owner for the rule.
Non-goals: changing `hindsight-night.py`, the gateway, or Hindsight.

## Decisions

- Reuse `gateway_holds` from `hindsight-night.py` by loading that module the way the tests
  do, rather than copying its rule into `llm_stats.py`. The state path comes from
  `hindsight-night.toml`'s `gateway_state`, so there is one default.
- `stall(calls, waiting, held=False)`: when `held`, return `None`.

## Risks / Trade-offs

If the slice job and gateway are both quiet, the stall check stays silent for up to 26 hours;
that is the same window the slice job itself stays out of.
