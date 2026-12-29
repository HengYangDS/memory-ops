## 1. Fix the import

- [x] 1.1 Edit `intent/words_audit.py`: import `hermes_chat` and `hermes_chats` from
      `symphron.extraction`; done when `mise run check` passes and symphron's interpreter runs
      `words_audit.py 3` without `ImportError`. (2026-12-29: import moved to `symphron.extraction`;
      `mise run check` passed; the audit ran with symphron 0.11.0 and no `ImportError`.)
