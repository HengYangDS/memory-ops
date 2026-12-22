---
subject: memory-ops:mechanisms
role: reference
state: canonical
relations: {}
---

# Memory mechanisms on this host

Inventory as of 2026-12-21. `memory-ops` owns the operations, configuration
and audits of every mechanism below; mechanisms that emerged from agent
harnesses keep their native stores until a migration is designed and accepted.
Rules files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), Skills, and code indexes
such as the `codebase-memory` MCP server are not memory mechanisms and stay
outside this repository.

## Hindsight

- API: launchd `io.vectorize.hindsight.api` and
  `io.vectorize.hindsight.control-plane`, serving `http://127.0.0.1:9077`.
  The API plist at `~/Library/LaunchAgents/io.vectorize.hindsight.api.plist`
  sets `PYTHONPATH` to `~/projects/memory-ops/hindsight`; on 2026-12-22 it was
  corrected from the removed `~/projects/agentic-workstation-notes/hindsight-ext`
  after that path caused a restart loop on a missing `hs_turn_time` module
  (backup at
  `~/.hindsight/profiles/io.vectorize.hindsight.api.plist.pre-pythonpath-20261222`).
- Runtime and carried patch: `hindsight-api` 1.3.3 runs from 2026-12-22
  (pid 81848, started 12:20:39 CST). D-42's local consolidation bound is
  ported to 1.3.3: stock `consolidator.py` sha256
  `cbd86fb4c4d61f4fd789e3bbb9e01670d270e26684d6ff5330441dcb0780c825`,
  bounded installed sha256
  `284d546b23bac1284ad33c36f4f76c1b5632d0a0176bcc0e127651692ac2abf8`;
  handoff and rollback copies are in
  `~/projects/handoffs/2026-12-22-hindsight-133/`. The daily audit step 5b
  compares the installed file with
  `~/projects/handoffs/2026-12-22-hindsight-133/consolidator.py.1.3.3-bounded-installed`.
- Coding-agent client: `~/.hindsight/coding-agent.json`, one bank per git
  project (`coding-agent::{gitProject}`), opt-in per repository, session
  retain on stop, pages via the API's sweep. `autoInject` is `none` since
  2026-12-21; recall is available on demand through the `hindsight` MCP tools
  (`hindsight_search_pages`, `hindsight_read_page`, `hindsight_reflect`).
- Documents: on 2026-12-22 01:44 CST, bank `coding-agent::aigw-cli` stored
  the 2026-12-21 aigw-cli daily review
  `aigw-cli-2026-12-21-screen-surface-ernie-5-1--b4530655a5fbbfadf966eb9928815dc30307991f9ad947844a7cdb5ae362759b`
  (28,688 characters, 51 memory units). API `original_text` matched
  `~/projects/aigw-cli/build/evidence/retrospective-20261221/aigw-cli.md`
  character for character. The retain was enqueued at 01:30:42, delayed by the
  API outage from 01:31:33 to 01:40 during the `hs_turn_time` path failure, and
  completed at 01:44:00.
- Model-work slice job: `hindsight/hindsight-night.py`, launchd
  `io.local.hindsight-night`, config `hindsight/hindsight-night.toml` linked at
  `~/.config/hindsight-night/config.toml`, state under
  `~/.local/state/hindsight-night/`.
- Audits: `hindsight/date_audit.py`, `hindsight/duplicate_audit.py`,
  `hindsight/llm_stats.py`.

## Claude Code auto memory

- Per-project stores: `~/.claude/projects/<project>/memory/`, one Markdown
  file per fact plus `MEMORY.md` as the session-loaded index. 255 real project
  directories on 2026-12-21, 1,227 files, 9.0 MB, 24 with a `MEMORY.md`.
- Machine-wide store: `~/.claude/projects/-Users-yheng/memory/`, 258 files,
  1.65 MB; `MEMORY.md` is 7.1 KB and loaded into every session in `~/`.
- Removed on 2026-12-21: 50,846 empty `memory/`-only project directories under
  `~/.claude/projects/` mapped from deleted `/private/var/.../T/` and
  `/private/tmp/` `remember-summarizer-cwd-*` paths (last written 2026-11-27,
  no process, command or config referenced them). The 377 temp project
  directories that hold session jsonl (`repowise-claude-cli-*`) and the 255
  real project memory stores were left in place.
- Not yet audited or backed up by this repository.

## Codex memory

- `~/.codex/memories/`: `MEMORY.md` (229 KB), `memory_summary.md` (13 KB),
  `raw_memories.md` (23 KB); `~/.codex/memories_v2/memory_summary.md` (268 B)
  is an empty v1 stub.
- Enabled in `~/.codex/config.toml` (`[memories]` `generate_memories = true`,
  `use_memories = true`). Curation uses the `codex-memory-curator` Skill.
- Not yet audited or backed up by this repository.

## Hermes memory

- `~/.hermes/memories/MEMORY.md` (3.2 KB) and `USER.md` (1.7 KB), enabled in
  `~/.hermes/config.yaml` (`memory.memory_enabled = true`,
  `memory_char_limit = 2200`). Curation uses the `omh-memory-curation` Skill.
- Not yet audited or backed up by this repository.

## Open items

- Confirm which stores are actively loaded by each harness and how they are
  bounded; add read-only audits and size checks here.
- Decide retention and backup for each store before any migration.
