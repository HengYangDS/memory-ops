# Design

## Context

In symphron 0.11.0 `hermes_chat` and `hermes_chats` are defined in
`symphron.extraction.hermes_chats`, and `symphron.extraction` re-exports them.

## Goals / Non-Goals

Goals: the daily audit runs again against the installed symphron. Non-goals: changing the audit's
checks or its output.

## Decisions

- Import the two functions from `symphron.extraction`, the package's public re-export, beside
  `extract_claude_code`, `extract_codex` and `read_hermes`.
- Keep every symphron import in `symphron_api()` so the unit test can call the same imports; the
  test runs it under symphron's own interpreter (found through `~/.local/bin/symphron`) and skips
  when that is not installed.

## Risks / Trade-offs

None: an import path only.
