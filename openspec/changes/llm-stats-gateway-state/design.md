# Design

## Context

`llm_stats.gateway_held()` loads `hindsight-night.py` and asks its own hold rule (D-240). The
slice job now exposes the rule as `gateway_state(cfg, now_ts)` whose first element is the hold.

## Goals / Non-Goals

Goals: the audit's stall check calls the existing rule again.
Non-goals: no change to the hold rule or `hindsight-night.py`.

## Decisions

- Call `night.gateway_state(cfg, time.time())[0]`; the running element is unused here.
- The test stub mirrors the real signature so a renamed function fails the test.

## Risks / Trade-offs

None.
