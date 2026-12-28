## 1. Gate the stall check on the gateway hold

- [x] 1.1 `hindsight/llm_stats.py`: read the slice job's hold rule (`gateway_holds`) from
      `hindsight-night.py` and its `gateway_state` default; pass it to `stall()`, which returns
      no stall while held; done when `llm_stats.main` exits 0 on a held state.
- [x] 1.2 `hindsight/test_llm_stats.py`: cover the held case (no stall), the unheld case (stall
      reported), and that `main` asks the hold rule; done when
      `mise run check` passes in the work lane.
