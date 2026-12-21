# Design

## Context

`memory-ops` holds the host's Hindsight slice job and audits. It was adopted
into ETHOS on 2026-12-21; `ethos status` lists repository paradigm gaps that
block a passing status.

## Goals / Non-Goals

Goals: satisfy every repository paradigm gap, keep the live Hindsight scripts
behaving as before, and keep one toolchain owner for checks. Non-goals:
changing the Hindsight configuration, its banks, or the launchd jobs.

## Decisions

- Keep `hindsight/hindsight-night.py` as the launchd entry point and move
  cohesive helpers into modules beside it, each at most 500 effective lines.
- Use mise tasks as the only toolchain verbs instead of a root `justfile`.
- Move `MECHANISMS.md` under `hindsight/` or a product directory so the root
  catalog shrinks.

## Risks / Trade-offs

- Splitting the entry module changes imports; the unit suite and a direct run
  verify the cutover.
- Moving documents changes links; README stays the navigation owner.
