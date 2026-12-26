## 1. Paradigm files

- [x] 1.1 Add `.gitattributes`, `.editorconfig`, `CHANGELOG.md`, `VERSION`,
      `CONTRIBUTING.md` and the `.gitignore` entry; verify `ethos status` no longer
      lists those paradigm gaps. (2026-12-26: the files are at the root since commit
      `6917d6f`, `.gitignore` carries `__pycache__/`, `/build/` and `.DS_Store`, and
      `ethos status --json` reports `pass` with no required gap.)
- [x] 1.2 Open `AGENTS.md` with the ETHOS paragraph and declare the root catalog;
      verify the root-catalog gaps clear. (2026-12-26: `AGENTS.md` opens with the ETHOS
      entry paragraph; the catalog is `README.md` naming `docs/mechanisms.md` (moved
      from the root `MECHANISMS.md`) and the root `justfile` was removed once the mise
      tasks covered its commands; `ethos status --json` reports `pass` with no required
      gap.)

## 2. Toolchain verbs

- [x] 2.1 Add `bootstrap`, `check` and `fix` tasks to `.config/mise/config.toml`;
      verify `mise run check` passes. (2026-12-26: the three tasks are in the file;
      `mise run check` ran prettier and both unit suites and passed.)

## 3. Code-size ceiling

- [x] 3.1 Declare 700 effective lines with a reason in `.ethos/rules.toml`;
      verify `ethos status` clears the code-size gap and the unit suite passes.
      (2026-12-26: `.ethos/rules.toml` sets `code_effective_lines = 700` with its reason;
      `ethos status --json` reports `pass` with no required gap and the unit suites
      pass.)
