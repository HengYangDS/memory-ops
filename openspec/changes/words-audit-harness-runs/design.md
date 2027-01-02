## Context

`audit()` counts a conversation's typed messages as `inside` when a record serves it and reports
`MISSED` for any not in the ledger; only an unserved conversation in a temporary folder was left
out. The 2027-01-02 finding: three `codex exec` sessions started by the skills-audit harness in a
removed agent-skills worktree under
`.../skills-audit/l2-.../runs/data-department-work/codex/work`, served by the `ethos-product`
record (scope `/Users/yheng`).

## Goals / Non-Goals

Goals: a skills-audit harness run is not counted as the owner's typed words, served or not.
Non-goals: changing what other worktree conversations count as; reading the Codex session header's
`originator` (the folder rule already covers Claude Code and Codex harness runs alike).

## Decisions

- Rename `temporary(cwd)` to `harness_run(cwd)` and return true for a folder under the temp
  directory or `/tmp`, or with a `skills-audit` path component.
- Check `harness_run(cwd)` before `served`, as the module docstring already said a harness run is
  left out.

## Risks / Trade-offs

An owner session whose folder lies inside a directory named `skills-audit` would be left out; no
such folder is used for owner sessions, and the worktree run folders are named that way by the
harness.
