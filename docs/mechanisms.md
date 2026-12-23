---
subject: memory-ops:mechanisms
role: reference
state: canonical
relations: {}
---

# Memory mechanisms on this host

Inventory and audit as of 2026-12-23. `memory-ops` owns the operations,
configuration and audits of every mechanism below; mechanisms that emerged
from agent harnesses keep their native stores until a migration is designed
and accepted. Rules files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), Skills, and
code indexes such as the `codebase-memory` MCP server are not memory mechanisms
and stay outside this repository.

## Hindsight

- API: launchd `io.vectorize.hindsight.api` and
  `io.vectorize.hindsight.control-plane`, serving `http://127.0.0.1:9077`.
  The API plist at `~/Library/LaunchAgents/io.vectorize.hindsight.api.plist`
  sets `PYTHONPATH` to `~/projects/memory-ops/hindsight`; on 2026-12-22 it was
  corrected from the removed `~/projects/agentic-workstation-notes/hindsight-ext`
  after that path caused a restart loop on a missing `hs_turn_time` module
  (backup at
  `~/.hindsight/profiles/io.vectorize.hindsight.api.plist.pre-pythonpath-20261222`).
- Runtime and carried patch: `hindsight-api` 1.4.0 runs from 2026-12-23
  12:21 CST (pid 51457, after the 10:13 toolchain upgrade replaced the
  package). D-42's local consolidation bound was re-applied to 1.4.0:
  stock `consolidator.py` sha256
  `cbd86fb4c4d61f4fd789e3bbb9e01670d270e26684d6ff5330441dcb0780c825`,
  bounded installed sha256
  `284d546b23bac1284ad33c36f4f76c1b5632d0a0176bcc0e127651692ac2abf8`;
  handoff and rollback copies are in
  `~/projects/handoffs/2026-12-22-hindsight-133/`. The daily audit step 5b
  compares the installed file with
  `~/projects/handoffs/2026-12-22-hindsight-133/consolidator.py.1.4.0-bounded-installed`.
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
  file per fact plus `MEMORY.md` as the session-loaded index. On 2026-12-23:
  25 non-empty project stores, 1,234 Markdown files, about 9.0 MB; 25
  `MEMORY.md` indexes with 997 local links and 0 broken links. 193 empty
  `memory/` directories were removed on 2026-12-23; all remaining stores have
  files.
- Machine-wide store: `~/.claude/projects/-Users-yheng/memory/`, 258 files,
  1.65 MB; `MEMORY.md` is 7.3 KB and loaded into every session in `~/`.
- Findings from the 2026-12-23 audit: 144 exact-content duplicate groups
  (320 files) across project stores, all referenced by their own `MEMORY.md`;
  79 same-name/different-content groups; 212 files in the global store are
  not in `MEMORY.md` but are linked from other memory files; several oversized
  files exist (largest 632 KB, 611 KB, 606 KB). On 2026-12-23 the 176
  duplicate copies outside one canonical file per group were replaced with
  APFS copy-on-write clones; `MEMORY.md` indexes were not changed. Backups,
  manifest and rollback script are in
  `~/projects/handoffs/2026-12-23-claude-memory-dedupe/`. Stale-content review
  remains open.
- Session transcripts: 33,638 JSONL files, 48.45 GB; `cleanupPeriodDays` is 365. These are harness session logs, not memory stores.

## Codex memory

- `~/.codex/memories/`: 328 files, 973 KB; `MEMORY.md` (229 KB, 1,624 lines),
  `memory_summary.md` (13 KB), `raw_memories.md` (23 KB, updated 2026-12-23);
  the directory has its own Git baseline (`c4e9799`).
  `~/.codex/memories_v2/memory_summary.md` (268 B) is an empty v1 stub.
- Enabled in `~/.codex/config.toml` (`[memories]` `generate_memories = true`,
  `use_memories = true`). Curation uses the `codex-memory-curator` Skill.
- The 2026-12-23 curator inventory/risk scan found repo-specific, temporary,
  absolute-language and sensitive-category mentions; most were generated
  `.git`/`.tmp` noise, and no duplicate long lines were found in `MEMORY.md`.
  Content curation remains open.
- Session logs: 1,466 JSONL files, 20.1 GB; `archived_sessions` 6,165 files,
  11.7 GB.

## Hermes memory

- `~/.hermes/memories/MEMORY.md` (3.2 KB) and `USER.md` (1.7 KB), enabled in
  `~/.hermes/config.yaml` (`memory.memory_enabled = true`,
  `memory_char_limit = 2200`, `user_char_limit = 1375`, `provider: omh`).
  Curation uses the `omh-memory-curation` Skill.
- On 2026-12-23 the stale USER.md claim that the single `workstation` command
  is preferred was corrected to match MEMORY.md: the old `agent`/`workstation`
  controllers are removed. Backup:
  `~/projects/handoffs/2026-12-23-memory-cleanup-backups/USER.md.bak`.
- OMH review queue: 10 pending cards on 2026-12-23, one marked blocked; they
  remain for review under the `omh-memory-curation` procedure.
- Session logs: 61 files, 6.6 MB; `state.db` 492 MB.

## Open items

- Add read-only audits for Claude Code, Codex and Hermes memory stores to this
  repository, including duplicate/stale/oversized checks and retention/backup.
- Review oversized Claude memory files and stale-content claims; do not
  delete memory content without an approved plan and backup.
- Review the OMH pending cards and decide backup/retention for the large
  session-log stores.
