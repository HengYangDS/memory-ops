# Declare the accepted_ff release mirror

## Why

`main` is the release branch and `dev` the accepted branch. In this repository `main` still stands
at `46e4e78` (2026-12-21) while `dev` is at `a668c2c`, and ETHOS refuses a plain fast-forward of
the release branch: `git fetch origin main:main` is blocked by the reference-transaction hook with
`release_ref_move_no_ref_intent`, and `ethos land --release` preview is blocked by
`release_tag_not_declared`. The other managed repositories declare
`[release] mirror = "accepted_ff"` in `.ethos/release.toml`, and their closeouts fast-forward the
release branch along with the accepted branch.

## What Changes

- `.ethos/release.toml`: the `[release]` table gains `mirror = "accepted_ff"`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Configuration only; `skip_specs: true`.

## Impact

`.ethos/release.toml` only. No runtime code, tests or publication peers change.
