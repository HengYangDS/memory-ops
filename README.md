# memory-ops

Host-side scripts and configuration for this machine's memory mechanisms. It
started on 2026-12-21 with the Hindsight slice job moved out of
`agentic-workstation-notes`; Hindsight is one tool under this repository, not
its whole scope.

## Why it exists

On 2026-12-21 the owner moved the host's memory mechanisms out of
`agentic-workstation-notes` into this repository, so Hindsight operations no
longer live beside the notes, rules and skills. `queue-ticket.py` stays in
`agentic-workstation-notes` and is reached through its link in
`~/.local/libexec/agent/`; nothing here copies it.

## Memory mechanisms on this host

[docs/mechanisms.md](docs/mechanisms.md) lists every memory mechanism this repository accounts for:
symphron, Hindsight, Claude Code auto memory, Codex memory and Hermes memory, with their
stores, activation and open items.

## Layout

- `hindsight/`: the Hindsight model-work slice job (`hindsight-night.py`, run
  once a minute by launchd `io.local.hindsight-night`), its configuration
  (`hindsight-night.toml`), the daily gateway consolidation job
  (`hindsight-gateway.py`, launchd `io.local.hindsight-gateway`, config
  `hindsight-gateway.toml`), the date, duplicate and usage audits, and their
  unit tests.
- `intent/`: the daily audit that what the owner typed in Claude Code, Codex and Hermes reached the symphron ledger, and
  that the ledger reached each conversation.
- `docs/mechanisms.md`: the inventory of every memory mechanism on this host.
- `openspec/`: accepted Change intent and its task progress, under ETHOS.
- `.config/mise/`: the ETHOS pin that `hindsight-night.py` resolves through
  `ticket_root`, the same rule every host-queue entry uses.

## Live links

- `~/.local/libexec/agent/hindsight-night.py` points to
  `hindsight/hindsight-night.py`.
- `~/.config/hindsight-night/config.toml` points to
  `hindsight/hindsight-night.toml`.
- `~/.local/libexec/agent/hindsight-gateway.py` points to
  `hindsight/hindsight-gateway.py`.
- `~/.config/hindsight-gateway/config.toml` points to
  `hindsight/hindsight-gateway.toml`.

An edit here is live at once. `mise run check` runs the formatting check over
Markdown and every unit suite under `hindsight/` and `intent/`.

## License

memory-ops is released under the [MIT License](LICENSE).
