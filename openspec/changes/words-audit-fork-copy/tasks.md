## 1. Match a copied message under another session

- [x] 1.1 Add tests to `intent/test_words_audit.py`: a message stored under another session with
      the same id and time is not missed, and one with the same time but another id is still
      missed; done when the first fails on the current code and both pass after the change in
      `missing()`, and `mise run check` passes.
