# Design

## Context

See proposal.md - Why. `docs/mechanisms.md` carries the operating record of the Hindsight
mechanisms; its gateway entries are factual notes added as events happen (`9d687f8`, `db71fb0`).

## Goals / Non-Goals

Goals: the record matches the files it describes (the gateway config names
`claude-code-haiku-5-5`) and carries the 12-27 run and the 12-26 cause as observed.
Non-goals: changing any gateway code or configuration, or the OpenSpec capability specs beyond
what already exists.

## Decisions

- State the 12-26 Bedrock cause as the log shows it: `ValidationException: tools: List should
have at least 1 item after validation, not 0` (warnings.log, 23 occurrences).
- Record the Python 3.14 check as a resolution only (`uv pip compile`, `uv pip install
--dry-run`: 219 packages, all wheels); no install or switch was made.

## Risks / Trade-offs

None: a documentation-only edit.
