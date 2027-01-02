## 1. Leave skills-audit harness runs out of the words audit

- [x] 1.1 Add tests in `intent/test_words_audit.py`: a served skills-audit run folder is left out, a served temporary folder is left out, and a served ordinary worktree folder is still counted and flagged; done when the first two fail on the base code and all pass after the change, and `mise run check` passes.
