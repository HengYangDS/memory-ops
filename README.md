# memory-ops

Host-side scripts and configuration for this machine's memory mechanisms. It
started on 2026-12-21 with the Hindsight slice job moved out of
`agentic-workstation-notes`; Hindsight is one tool under this repository, not
its whole scope.

## Layout

- `hindsight/`: the Hindsight model-work slice job (`hindsight-night.py`, run
  once a minute by launchd `io.local.hindsight-night`), its configuration
  (`hindsight-night.toml`), the date, duplicate and usage audits, and their
  unit tests.
- `.config/mise/`: the ETHOS pin that `hindsight-night.py` resolves through
  `ticket_root`, the same rule every host-queue entry uses.

## Live links

- `~/.local/libexec/agent/hindsight-night.py` points to
  `hindsight/hindsight-night.py`.
- `~/.config/hindsight-night/config.toml` points to
  `hindsight/hindsight-night.toml`.

An edit here is live at once. `just check` runs the formatting check over
Markdown and every unit suite under `hindsight/`.
