# Design

## Context

`load_branch_role_policy` reads the committed release binding. Without a mirror declaration the
release branch is `independent`, so every ref move needs a release operation with a declared tag;
that path does not exist in this repository (no `v*` tag is declared in policy and `git tag` is
empty). With `mirror = "accepted_ff"` a closeout aligns the release branch to the accepted head.

## Goals / Non-Goals

Goals: `main` follows `dev` at closeout without a release tag.
Non-goals: no change to tags, version files or publication peers.

## Decisions

- Declare the mirror in `.ethos/release.toml`, the binding the paradigm already reads, matching
  `ethos`, `symphron`, `agentic-workstation-notes`, `dmgr` and `filmkit`.

## Risks / Trade-offs

- From now on `main` moves only with a closeout; a manual `git push` of `dev` to `main` without a
  closeout is no longer the way.
