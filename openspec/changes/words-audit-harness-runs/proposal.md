## Why

The 2027-01-02 audit's step 11 (`words_audit.py 3`) exited 2 with three `MISSED` lines for Codex
sessions whose folder was
`.../agent-skills-worktrees/20261231-ddwg-pin-v114/skills-audit/l2-20261231-ddwg-update/runs/data-department-work/codex/work`.
Those sessions are `codex exec` runs (header `originator=codex_exec`, first message the AGENTS.md
instructions prompt) started by the skills-audit harness, not the owner's words. The harness also
runs Claude Code under the same `skills-audit/.../runs/<skill>/<agent>/work` folders. `temporary()`
only recognized the system temp folder and `/tmp`, and was consulted only when no record served
the conversation; the `ethos-product` record (scope `/Users/yheng`) serves the worktree path, so
the prompts were counted in scope and reported missed.

## What Changes

- `intent/words_audit.py`: a conversation whose folder is a `skills-audit` run directory (a path
  with a `skills-audit` component) is a harness run and left out of the audit, like a temporary
  folder; the temporary-folder check applies before the served check, so a harness run is left out
  even where a record serves its folder.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. `.openspec.yaml` sets `skip_specs: true`.

## Impact

`intent/words_audit.py` and its tests only.
