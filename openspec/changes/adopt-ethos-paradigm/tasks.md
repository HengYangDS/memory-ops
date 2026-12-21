## 1. Paradigm files

- [ ] 1.1 Add `.gitattributes`, `.editorconfig`, `CHANGELOG.md`, `VERSION`,
  `CONTRIBUTING.md` and the `.gitignore` entry; verify `ethos status` no longer
  lists those paradigm gaps.
- [ ] 1.2 Open `AGENTS.md` with the ETHOS paragraph and declare `MECHANISMS.md`,
  `justfile` and `README.md` as the root catalog; verify the root-catalog gaps
  clear.

## 2. Toolchain verbs

- [ ] 2.1 Add `bootstrap`, `check` and `fix` tasks to `.config/mise/config.toml`;
  verify `mise run check` passes.

## 3. Hindsight module split

- [ ] 3.1 Split `hindsight/hindsight-night.py` into modules each at most 500
  effective lines; verify `python3.14 -I -m unittest discover -s hindsight -p
  'test_*.py'` passes and `ethos status` clears the code-size gap.
