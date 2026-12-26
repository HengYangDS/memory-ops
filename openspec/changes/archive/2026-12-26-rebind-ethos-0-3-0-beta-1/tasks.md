## 1. Pin and shared rule

- [x] 1.1 Move `"github:HengYangDS/ethos"` in `.config/mise/config.toml` from 0.2.0 to
      0.3.0-beta.1 and regenerate `.config/mise/mise.lock` with native `mise lock`; done when the
      lock holds 0.3.0-beta.1 for macos-arm64 with the checksum equal to the release's
      `SHA256SUMS` and `mise lock --check --json` reports no problem. (2026-12-26: `mise lock`
      wrote `lockfile_version = 5` and pruned the 0.2.0 entry; the checksum is `9ac841d7…`, equal
      to the release's `SHA256SUMS`; `mise lock --check --json` reports no problem on 3 targets;
      `mise install --locked` reports 5 of 5 tools installed.)
- [x] 1.2 Update `uv.lock` to the latest stable releases admitted by the 24-hour age (pygments
      2.21.0 -> 2.21.1); done when `uv lock --check` passes and `mise lock --check --json` keeps
      passing. (2026-12-26: `uv lock --upgrade` moved pygments 2.21.0 -> 2.21.1 and
      `uv lock --check` passes; no third-party mise tool lags.)
- [x] 1.3 Apply `ethos lane repair-paradigm --apply` so `openspec/config.yaml` carries the new
      shared design rule on derived measures and protected outcomes; done when the paradigm
      report has no required gap and `openspec/config.yaml` carries the rule in its design rules.
      (2026-12-26: with `ETHOS_CHANGE=rebind-ethos-0-3-0-beta-1`, the apply reported `repaired`
      for `repository_paradigm_openspec_rules:openspec/config.yaml:rules.design`.)
- [x] 1.4 Rebind the repository runtime to 0.3.0-beta.1 with `ethos hook install` and record the
      rollback digest; done when `ethos status --json` reports 0.3.0-beta.1 with no required gap.
      (2026-12-26: `ethos hook install --runtime <0.3.0-beta.1 runtime> --reason …` selected
      digest `afc4dcbf…` (source commit `c007b088`) and wrote the successor receipt
      `.git/ethos/receipts/runtime-selection/0.2.0.json`; `ethos --version` reads 0.3.0-beta.1
      and `ethos status --json` reports `pass` with no required gap.)
- [x] 1.5 Record the move under `Unreleased` in `CHANGELOG.md`; done when
      `ethos lane format --check --json` passes. (2026-12-26: `Unreleased` has a `Changed` entry
      for the pin, the shared rule and the tool moves.)

## 2. Verification

- [x] 2.1 Check the repository on 0.3.0-beta.1; done when `mise run check` passes and
      `ethos prove --readiness --execute` passes. (2026-12-26 on commit `5006e99`:
      `mise run check` passed: prettier and the two suites (89 hindsight tests with 9 skipped,
      19 intent tests); readiness passed with no gap.)

Workflow follow-up, not tasks: archive, one full proof of the archive head, landing on `dev`,
publication to the forge, and the Lane's retirement.
