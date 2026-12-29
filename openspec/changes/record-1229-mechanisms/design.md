# Design

## Context

`docs/mechanisms.md` carries the operating record of the Hindsight mechanisms; gateway entries
are factual bullets added as runs happen. Its last Hindsight bullet is the 12-28 run. The
words-audit bullet ends with the 12-26 fixes.

## Goals / Non-Goals

Goals: the record carries the 12-29 gateway failure and its cause as observed, the fix that
follows from it, and the 12-29 words-audit fixes; `CONTRIBUTING.md` names both test suites.
Non-goals: changing gateway or slice-job code, configuration, or any capability spec.

## Decisions

- Figures come from `~/.local/state/hindsight-gateway/state.json` and the gateway log; the
  night job's page-slice times and reloads from `~/.local/state/hindsight-night/log`; the
  database restarts from the pg0 postgres log (UTC); the fixes from the commits named.

## Risks / Trade-offs

None: a documentation-only edit.
