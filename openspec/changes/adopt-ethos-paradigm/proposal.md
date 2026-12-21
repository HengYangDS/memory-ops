# Adopt the ETHOS repository paradigm

## Why

memory-ops was adopted into ETHOS on 2026-12-21, but `ethos status` still
reports repository paradigm gaps: the required root files, text normalization,
toolchain verbs, OpenSpec rules, root catalog and per-file code size limit.
Closing them lets the repository pass its governance checks and keeps the live
Hindsight scripts under one governed toolchain.

## What Changes

- Add `.gitattributes`, `.editorconfig`, `CONTRIBUTING.md`, `VERSION` and
  `CHANGELOG.md` as the paradigm requires.
- Open `AGENTS.md` with the ETHOS entry paragraph.
- Add `bootstrap`, `check` and `fix` tasks to `.config/mise/config.toml`.
- Move `MECHANISMS.md` under a product directory and remove the root `justfile`
  once mise tasks cover its commands.
- Declare a repository code-size ceiling of 700 effective lines in
  `.ethos/rules.toml` with a reason, keeping `hindsight/hindsight-night.py` as
  one live entry point.
- Add `.DS_Store` to `.gitignore` so the accepted root is clean under isolated
  Git configuration.

## Capabilities

### New Capabilities

- `repository-governance`: the repository's required files, toolchain verbs and
  text normalization satisfy the ETHOS repository paradigm.

### Modified Capabilities

None.

## Impact

`AGENTS.md`, `README.md`, `.gitignore`, `.config/mise/config.toml`,
`openspec/config.yaml`, `hindsight/` modules and their tests, and the location
of `MECHANISMS.md` and `justfile`.
