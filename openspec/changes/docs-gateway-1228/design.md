# Design

## Context

`docs/mechanisms.md` carries the operating record of the Hindsight mechanisms; gateway entries
are factual bullets added as runs happen (`9d687f8`, `db71fb0`, `d139e68`). The last bullet
(12-27) ends with the model switch taking effect on the next 00:30 run.

## Goals / Non-Goals

Goals: the record carries the first `claude-code-haiku-5-5` run as observed on 2026-12-28.
Non-goals: changing gateway code or configuration, or any capability spec.

## Decisions

- Take every figure from `~/.local/state/hindsight-gateway/state.json` and the gateway log's
  `START`/`DONE` lines; the local slice state from `~/.local/state/hindsight-night/log`.

## Risks / Trade-offs

None: a documentation-only edit.
