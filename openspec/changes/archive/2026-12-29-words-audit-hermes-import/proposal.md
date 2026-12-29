# Fix the symphron Hermes import in the daily words audit

## Why

symphron 0.11.0 moved `hermes_chat` and `hermes_chats` out of
`symphron.extraction.extract_hermes` into `symphron.extraction.hermes_chats`, re-exported from
`symphron.extraction`. On 2026-12-29 09:17 the Hindsight daily audit's step 11 ran
`intent/words_audit.py 3` and failed with `ImportError: cannot import name 'hermes_chat'`, so the
audit produced no result.

## What Changes

- `intent/words_audit.py`: import `hermes_chat` and `hermes_chats` from `symphron.extraction`
  beside the other extractors; the symphron imports move into one `symphron_api()` function.
- `intent/test_words_audit.py`: a regression test calls `symphron_api()` with symphron's own
  interpreter and skips when symphron is not installed, so a renamed export shows in `mise run
check` on this host.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `.openspec.yaml` sets `skip_specs: true`.

## Impact

`intent/words_audit.py` and `intent/test_words_audit.py` only.
