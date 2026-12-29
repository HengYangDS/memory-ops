## 1. Hold page slices while the gateway runs

- [x] 1.1 `hindsight/hindsight-night.py`: add `gateway_state()` and make `decide()` refuse the
      pages slice while the gateway state says `running` and is fresh; `hindsight/test_hindsight_night.py`:
      a running gateway delays the page slice until an ok run ends; done when `mise run check` passes.
      (2026-12-29: replaced `gateway_holds()` with `gateway_state()` returning (hold, running); `decide()` holds pages while running;
      `mise run check` passed with the new `test_a_running_gateway_waits_before_a_page_slice`.)
