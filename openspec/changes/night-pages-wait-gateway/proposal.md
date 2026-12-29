# Wait for the gateway run before a page slice reloads the API

## Why

On 2026-12-29 the gateway's 00:30 run failed at 01:05:46: 11 banks got `ConnectionRefusedError`
on the API's embedded PostgreSQL (127.0.0.1:5433) and one a search `TimeoutError`; 486 calls,
0 failed, 5.3 yuan, waiting 760 → 370. The night job had queued a page slice at 00:41:55; its
`set_api(pages=True)` reloads the API (bootout/bootstrap, rewriting the plist) and restarts
PostgreSQL while the gateway is consolidating. On 12-27 and 12-28 the page slice began after the
gateway finished (12-28: 01:16:57 against 01:16:10) and the runs succeeded.

## What Changes

- `hindsight/hindsight-night.py` `decide()`: while the gateway state says a run is in progress
  (`running` and started within `gateway_stale_minutes`), no page slice is queued; `gateway_running`
  reads that state beside `gateway_holds`.
- `hindsight/test_hindsight_night.py`: a running gateway delays a page slice and the slice is
  queued once the run ends ok.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `.openspec.yaml` sets `skip_specs: true`.

## Impact

`hindsight/hindsight-night.py` and its test only.
