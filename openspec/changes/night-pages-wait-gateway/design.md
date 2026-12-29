# Design

## Context

A page slice calls `set_api(cfg, pages=True)` and `set_api(cfg, pages=False)`; each writes the API
plist and calls `reload_api`, which boots the API out and back in, stopping and starting its
embedded PostgreSQL (pg0). The gateway job runs at 00:30 and connects to the same pg0. `decide()`
already treats a running gateway as holding consolidation (`pending = 0`), which lets a page
slice start during the run.

## Goals / Non-Goals

Goals: no page slice starts while the gateway run is in progress. Non-goals: changing the
gateway's retries or the page slice's own reload.

## Decisions

- Add `gateway_running(cfg, now_ts)` and share the state read with `gateway_holds`; in `decide()`
  a running gateway forbids the pages choice, so the night job waits until the run ends.
- The gateway's database retries stay as they are: `hindsight_api.engine.db_utils` already
  retries `OSError`/`ConnectionError`, and the API reload is what removes the cause.

## Risks / Trade-offs

Page slices start later on a night whose gateway ran long; the night window is 00:30–08:00 and the
gateway took 24–46 minutes on 12-27 and 12-28.
