# repository-governance Specification

## Purpose

Keep this repository's required files, toolchain verbs, quality gates and Hindsight
script behaviour within the ETHOS repository paradigm.

## Requirements

### Requirement: Repository paradigm files

The repository SHALL keep `.gitattributes`, `.editorconfig`, `CONTRIBUTING.md`,
`VERSION`, `CHANGELOG.md` and the ETHOS entry paragraph in `AGENTS.md`.

#### Scenario: Paradigm audit passes

- **WHEN** `ethos status --root ~/projects/memory-ops` runs
- **THEN** none of `repository_paradigm_*` appears in `required_gaps`.

### Requirement: Toolchain verbs

The mise configuration SHALL declare `bootstrap`, `check` and `fix` tasks that
run the repository's native commands.

#### Scenario: Check task runs every suite

- **WHEN** `mise run check` runs in the repository
- **THEN** it checks Markdown formatting and runs the `hindsight` unit suites.

### Requirement: Hindsight slice job stays one behaviour

The code-size ceiling declared in `.ethos/rules.toml` SHALL accommodate
`hindsight/hindsight-night.py` without changing its command-line behaviour.

#### Scenario: Unit suite passes under the declared ceiling

- **WHEN** `python3.14 -I -m unittest discover -s hindsight -p 'test_*.py'` runs
- **THEN** every existing test passes and each file stays within the repository
  ceiling declared in `.ethos/rules.toml` (700 effective lines).
