## 1. Follow the renamed rule

- [x] 1.1 `hindsight/llm_stats.py`: `gateway_held()` calls `night.gateway_state(cfg, time.time())[0]`;
      `hindsight/test_llm_stats.py`: the stub defines `gateway_state` returning `(ok, False)`.
      Done when `mise run check` passes.
      (2026-12-29: `mise run check` passed.)
