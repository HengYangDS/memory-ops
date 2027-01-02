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

## One home for each kind

Settled by the committee of 2026-12-23 and accepted by the owner that day.

| Kind                                                     | Home                                                    |
| -------------------------------------------------------- | ------------------------------------------------------- |
| The owner's words, readings and what became of a message | symphron ledger                                         |
| A standing instruction in force                          | the rules file; its ledger item closes in the same turn |
| Unfinished work                                          | the repository's own task list                          |
| A current value                                          | the configuration or system itself                      |
| What happened                                            | session files; Hindsight is a searchable copy           |
| A lesson not yet in a test, rule or Skill                | each agent's own memory                                 |

There is no merged store and no sync between them.

## symphron: the owner's words

- Product and guide: `~/projects/symphron`. Ledger: `~/.config/symphron/records/`, in the nightly kopia sources since
  2026-12-23, with one restore checked that day. Hooks run in Claude Code, Codex and Hermes.
- Coverage: one record, `ethos-product`, is scoped to the home directory since 2026-12-23, so a new project needs no
  entry. Each item names the projects it applies to; one without a path reaches every conversation. The older
  `supply-chain` record names a few finished conversations; its items were closed or moved that day and it has ended.
- Delivery (since symphron 0.8.0): the whole record at a session's first prompt, on resume, clear and fork, and after
  compaction; between them only what changed. Unfiled messages are quoted only to the conversation they were typed in.
- Codex and Hermes: a live turn in each received the record and was stored on 2026-12-23. Hermes needs symphron 0.9.0:
  its turns run in the gateway process, and older versions took that process's folder for the conversation's. Neither
  client states who wrote a message, so symphron stores theirs as origin unproved: kept, but never taken as the
  owner's confirmation.
- Audit: `intent/words_audit.py`, called by the daily audit task, compares the conversations of the three agents with the
  ledger through symphron's own extractors, names a conversation that was never served, and names a new item that has
  no path.
  On 2026-12-25 it also knows the fleet-wide items (`EVERY_PROJECT`) meant for every project (`1d1b532`), skips
  conversations whose folder resolves under the temp directory or `/tmp` (test-harness runs, since Codex and
  Hermes do not say who wrote a message; `9c9eac8`), and matches a Codex message stored before symphron 0.10.2
  under its completed item's id through `completed_id` (`79d8ff2`).
  On 2026-12-29 it imports `hermes_chat` and `hermes_chats` from `symphron.extraction` after symphron 0.11.0 moved
  them out of `extract_hermes` (the daily audit failed with ImportError at step 11; `1192b00`, test `fde2bd6`), and
  counts a forked Claude Code conversation's copied words under the parent session's stored record (`b4f5494`).
- Private Hermes chats have no folder, so the record names them one by one in `chats` of
  `~/.config/symphron/config.toml` (symphron 0.10.0): one on WeChat and one on WeCom, both with the owner alone. Their 50
  older messages were read in on 2026-12-23. The agent there is shown only the items that apply everywhere. The audit
  names a private chat that no record serves.
- A turn that ends in an API error or an interrupt is stored at once since symphron 0.10.0; an interrupted turn was
  tested in all three clients. A single `claude -p` run that fails is not stored; the audit reports it.
- Before the ledger covered everything: the owner's older words were exported on 2026-12-23 to
  `~/projects/handoffs/2026-12-23-owner-words-older/`, which the nightly backup covers. The export holds the owner's
  side only; the agents' answers are in the session files alone.

## Hindsight

- API: launchd `io.vectorize.hindsight.api` and
  `io.vectorize.hindsight.control-plane`, serving `http://127.0.0.1:9077`.
  The API plist at `~/Library/LaunchAgents/io.vectorize.hindsight.api.plist`
  sets `PYTHONPATH` to `~/projects/memory-ops/hindsight`; on 2026-12-22 it was
  corrected from the removed `~/projects/agentic-workstation-notes/hindsight-ext`
  after that path caused a restart loop on a missing `hs_turn_time` module
  (backup at
  `~/.hindsight/profiles/io.vectorize.hindsight.api.plist.pre-pythonpath-20261222`).
- Runtime and carried patch: `hindsight-api` 1.4.1 since 2026-12-23 18:14 CST. It replaced 1.4.0, whose hourly
  maintenance failed on `session_retention_days` (upstream #7781). D-42's local bound on consolidation output is
  carried on it: installed `consolidator.py` sha256
  `284d546b23bac1284ad33c36f4f76c1b5632d0a0176bcc0e127651692ac2abf8`, stock
  `cbd86fb4c4d61f4fd789e3bbb9e01670d270e26684d6ff5330441dcb0780c825`. An upgrade overwrites it; the record, the patch
  script and the rollback copies are in `~/projects/handoffs/2026-12-22-hindsight-133/`, and the daily audit's step 5b
  compares the hashes.
- Coding-agent client: `~/.hindsight/coding-agent.json`, one bank per git
  project (`coding-agent::{gitProject}`), opt-in per repository, session
  retain on stop, pages via the API's sweep. `autoInject` is `none` since
  2026-12-21, so memory is looked up on demand. No MCP tool searches the stored facts directly:
  `hindsight_search_pages` and `hindsight_read_page` read the pages, and `hindsight_reflect` starts from the pages and
  may go on to the facts. For a direct search use `hindsight memory recall`.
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
- Consolidation backlog, recorded on the owner's word of 2026-12-23 23:54: 1,635 facts waited in 120 banks at 23:56, most
  in `coding-agent::yheng` (683), `coding-agent::ethos` (318) and `coding-agent::aigw-cli` (214), as the aigw-cli session
  read it from `pending_consolidation` in each bank's stats. By the slice job's log the backlog was 7 at the end of 12-12
  and 2,064 at the start of 12-20. The job runs only in a free host slot and yields to a waiting ticket: on 12-23 it ran
  67 slices for 470 minutes, 61 of them ended by yielding, and consolidated 817 facts while the backlog still rose from
  1,450 to 1,630.
- Cleared once on a gateway model, 2026-12-24 00:46 to 01:56, on the owner's word (D-236): every bank except
  `coding-agent::yheng` and `coding-agent::data-department-recruitment`, whose 715 facts wait for the local model. 1,051
  requests to Claude Haiku 5.5 on DMXAPI, none failed, about 13 yuan at Anthropic's list price; the main run took 932
  facts in 61 minutes. It ran in a process of its own, so the service kept its settings. It is no standing change: the
  local model goes on, and about 1,000 facts arrive a day. Record, scripts and the way back:
  `~/projects/handoffs/2026-12-24-hindsight-gateway-trial/`.
- Daily gateway consolidation, from 2026-12-24 (owner's D-240: 「日常走网关吧，本地模型作为 fallback」):
  `hindsight/hindsight-gateway.py`, launchd `io.local.hindsight-gateway` at 00:30 daily, config
  `hindsight/hindsight-gateway.toml` linked at `~/.config/hindsight-gateway/config.toml`, state under
  `~/.local/state/hindsight-gateway/`. Each run consolidates every bank's waiting facts on
  `claude-code-haiku-5-5` (Suhe.AI's Claude Code alias) through the Claude Code login path (reasoning low), 5 banks at once, cost cap 32 yuan at
  Anthropic's list price, deadline 120 minutes; it stops on a 401 or 403, after three failures in a row, past the cap
  or at the deadline. No bank is kept back: on the owner's word 「都走网关」 (D-241, 2026-12-24) the config's
  `excluded` list is empty, which is where any bank kept out again would be named. The local slice job reads its
  state file: an ok run holds consolidation for 26 hours (the local model queues no consolidation slice, and the night's page slices go ahead
  without waiting for one); a failed, missing or stale run hands the waiting facts back to the local model. Page
  refresh stays on the local model. Chosen on the 12-24 trial and clearance: 1,051 requests, none failed, about 12,000
  input and 1,000 output tokens per fact, about 13 yuan for a day's 945 facts; the blind comparison preferred it to the
  local model 9 times, tied 8 and lost once (one judge, weak evidence).
- Gateway and local retries for `Errno 49` (2026-12-25). Synology Drive's UI process loops pushing about 4.3 million
  recent files to its daemon on 127.0.0.1:49237, one short connection per push; in a burst up to 16,185 TIME_WAIT
  sockets on a host with 16,384 ephemeral ports, so any new localhost connection intermittently fails with
  `Can't assign requested address`; the Hindsight API's own requests were not exempt. Both Hindsight scripts now
  retry `EADDRNOTAVAIL`: the gateway 12 × 10 s (`7990b34`), on its opening and closing `waiting()`, `take_over()`
  and engine start, and `hindsight-night.py`'s `api()` 6 × 5 s (`a88c6f2`). The owner said 「我手动启动的」 and
  chose 「你自行做最佳决策」 on 2026-12-25, so Synology Drive stays running as he started it; the loop itself is
  Synology Drive's. The gateway's first 00:30 run on 2026-12-25 failed at once with a SyntaxError: two Python
  3.14-only `except A, B:` clauses in `hindsight-night.py`, loaded under hindsight-embed's Python 3.13.18 (0
  calls, 0 yuan; fixed `7155ae6`). A manual rerun at 05:51 failed on `Errno 49`; the rerun from 06:13 to 08:13 hit
  its 120-minute deadline: 1,591 calls, 0 failed, 19.4 yuan, waiting 1,544 → 315.
- On 2026-12-26 the gateway failed twice more before a real run, and `hindsight-night.py` still runs under the
  gateway's Python 3.13: the gateway runs on hindsight-embed's venv interpreter (3.13.18, `hindsight_api` lives in
  that venv; the API plist uses the same one). At 00:30 the run failed in 1 s with a SyntaxError at
  `queue-ticket.py` line 463 (3.14-only `except A, B:`): `hindsight-night.py` loaded that file at import time, and
  the gateway execs `hindsight-night.py` under 3.13 for `cancel()` only; `queue_ticket()` now loads it on first use
  (`bfa2318`). At 04:57 and 04:58 manual runs failed with `Not logged in` (5 failed, 0 calls): Claude Code 2.1.358
  no longer calls `apiKeyHelper` from `--settings`, so the gateway runs the helper itself and passes the key in
  `ANTHROPIC_API_KEY` (`668f7ef`). The run from 04:56 to 05:40 then consolidated waiting 369 → 77: 428 calls, 9
  failed, 4.98 yuan, 36.7 minutes, and stopped on `bank failed` (Claude Code reported `API Error: 400` from
  Bedrock).
- On 2026-12-27 the gateway's 00:30 run finished ok: 459 calls, 0 failed, 5.2 yuan, 24.1 minutes, waiting
  384 → 3, still on `claude-haiku-5-5`. The 12-26 Bedrock `API Error: 400` was a `ValidationException: tools:
List should have at least 1 item after validation, not 0` in `warnings.log` (23 times): Suhe.AI routes the
  plain name to Bedrock, which rejects the empty tool list the Claude Code provider sends, while the alias
  `claude-code-haiku-5-5` reaches the Anthropic-native path; the config was switched to it at 06:37
  (`a79c149`, OpenSpec `gateway-haiku-cc`, archived `100a66b`) and takes effect on the next 00:30 run. The same
  morning the API's `pending_consolidation` and the database's waiting count agreed bank by bank (255 = 255);
  the 30-count difference seen on 12-26 was not reproduced. The pinned hindsight-embed package set (1.4.1)
  resolves for Python 3.14 with wheels only (`uv pip compile` and `uv pip install --dry-run`: 219 packages, no
  source build); it was not installed or switched.
- On 2026-12-28 the gateway's 00:30 run made the first run on `claude-code-haiku-5-5` and finished
  ok: 1152 calls, 0 failed, 15.54 yuan, 46.1 minutes, waiting 901 → 43, no bank kept back. The
  local slice job yielded its 02:22 pages slice with 4 tickets waiting, and at 04:32 was waiting
  for rule 9's readings to hold (memory pressure 2).
- On 2026-12-29 the gateway's 00:30 run failed at 01:05:46: 486 calls, 0 failed, 5.3 yuan,
  35.8 minutes, waiting 760 → 370; 11 banks reported `ConnectionRefusedError [Errno 61]` on
  `127.0.0.1:5433` and one a `TimeoutError`, and the state record says `bank failed`. The night
  job had queued a page slice at 00:41:55 (admitted 00:42:18) during the run; the slice's
  `set_api` reloads restarted the API and its embedded pg0 database four times (00:42:37,
  01:13:32, 01:45:23, 01:46:17), which is also the API plist's 01:46 mtime. `gateway_holds()`
  treated a running gateway only as a consolidation hold, so a page slice could start during
  the run; on 12-27 and 12-28 the page slices began after the gateway had finished. The
  gateway's own retry was left unchanged (its `db_utils` already retries `OSError`);
  `hindsight-night.py` now refuses a page slice while a fresh gateway run is in progress
  (`gateway_state()` returns hold and running; `117ca8a`, Change `night-pages-wait-gateway`).
- Power-loss protection for the pg0 database (2027-01-02). The host lost power abruptly at 22:08 on
  2027-01-01; on the next boot PostgreSQL refused to start with `PANIC: could not locate a valid
checkpoint record at 36B/D7973F18` (the 8 KB WAL page holding the record was zeroed; the 22:06:54
  checkpoint had completed). The database was recovered at 09:30 with `pg_resetwal` after copying
  `pg_control` and `pg_wal` to `~/.local/state/hindsight-recovery/20270102-wal/`, losing at most the
  writes of 22:06:44–22:08:44. On the owner's request the audit session added
  `wal_sync_method=fsync_writethrough` to `HINDSIGHT_API_DATABASE_URL` in
  `~/.hindsight/profiles/coding-agent.env` line 1028
  (`pg0://hindsight-embed-coding-agent?fsync=on&wal_sync_method=fsync_writethrough`; backup
  `coding-agent.env.bak-20270102-pre-walsync`), because on macOS the default `open_datasync` does
  not issue `F_FULLFSYNC` and only `fsync_writethrough` flushes the WAL to disk. The API was
  restarted at 11:54:02 and `pg_settings` shows `fsync`, `synchronous_commit`, `full_page_writes`
  on and `wal_sync_method` `fsync_writethrough`. Recovery after a real power loss was not tested.
  The setting is in no repository template and is lost if an upgrade or reinstall rewrites the
  env file.
- What the backlog delays, as the aigw-cli session saw it: a search over stored facts (`hindsight memory recall`) finds a
  new document at once; `hindsight_reflect` and the pages do not. Its retrospective of 12-23, stored word for word at
  21:18 (12,626 characters, 16 memory units), came first in a recall at 23:50, while reflect found no record of that day
  and once built a wrong answer from memories of 12-07. By the service's log each of its four reflect calls that night
  stopped after one search of the pages; why it did not go on is not known. Only 7 of that bank's 28 pages had been
  refreshed since 12-20.
  For a recent event, use recall or the source file.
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
  `~/projects/handoffs/2026-12-23-claude-memory-dedupe/`.
- Gone-project stores archived on 2026-12-24 (T-42): the four stores whose
  project directory no longer exists (`agent-memory`, `ddwg-introduction-film`,
  `recruitment`, `codex-responses-proxy`; their `memory/` directories, 211
  files) were moved whole to
  `~/projects/handoffs/2026-12-23-claude-memory-archive/` with a SHA-256
  manifest and a README. Before the move the two files held in no live store
  were copied into one and indexed: `watchdog-plist-pythonpath-trap.md` into
  the `openai-responses-proxy` store, `shared-memory-targeted-edits.md` into
  the machine-wide store's `hub-sessions-and-tasks.md`. The recruitment
  session transcripts stayed under `~/.claude/projects/`.
- Stale-content review done on 2026-12-24 (T-42, committee plan steps 4-6). All
  moves are recorded with hashes in
  `~/projects/handoffs/2026-12-23-claude-memory-archive/` (manifest now 594
  entries; every file can be moved back):
  - The 19 duplicate groups left in the filmkit, dmgr and di-effect stores (51
    files, identical to the archived ddwg-introduction-film copy) were moved to
    the archive; their lines were removed from the three `MEMORY.md` files.
  - `historical-repos-gate-repair.md` (606 KB in the dmgr store, a prefix of the
    archived ddwg copy) moved once to
    `~/projects/di-effect/build/runtime/work/gate-repair/memory-history/`.
    `ethos-97f828-state.md` (632 KB) moved to
    `~/projects/ethos/build/evidence/ethos-97f828-state/`; the checkpoint script
    `~/projects/ethos/build/runtime/work/hardening/lane/checkpoint.zsh` now
    appends there.
  - Of the 401 `type: project` files and the 78 home-store files named for
    ETHOS, archpub or the gateway (29 of those not `type: project`), 331 were
    moved to the archive (2.48 MB, 18 stores), 98 kept and 1 left unchanged as
    unsure (`ethos-lane-from-sandboxed-session-2026-10-12.md`). Index lines and
    46 links in 7 home-store `hub-*.md` files to moved files were removed; 7
    kept aigw-cli files that shared an index line with moved links were
    re-indexed. Every store's files are reachable from its `MEMORY.md` and no
    index or hub link is broken.
- Session transcripts: 33,638 JSONL files, 48.45 GB; `cleanupPeriodDays` is 365. These are harness session logs, not memory stores.

## Codex memory

- `~/.codex/memories/`: 328 files, 973 KB; `MEMORY.md` (186 KB),
  `memory_summary.md` (13 KB), `raw_memories.md` (23 KB, updated 2026-12-23);
  the directory has its own Git baseline (`4de5c9f`; step 7 correction commit `74c1aea`).
  `~/.codex/memories_v2/memory_summary.md` (268 B) is an empty v1 stub.
- Enabled in `~/.codex/config.toml` (`[memories]` `generate_memories = true`,
  `use_memories = true`). Curation uses the `codex-memory-curator` Skill.
- Reviewed and cleaned on 2026-12-23: 5 groups and 60 entries deleted, 31 rewritten, mostly claims about tools,
  paths and settings that no longer exist. `MEMORY.md` went from 229 KB to 186 KB. Record, exact edit and rollback:
  `~/projects/handoffs/2026-12-23-codex-memory-cleanup/`. Whether Codex's next background consolidation keeps it is
  not yet known.
- Ad hoc notes corrected on 2026-12-24 (T-42, committee plan step 7): 49 of the 134 notes in
  `~/.codex/memories/extensions/ad_hoc/notes/` got one correction line under the title naming what the
  2026-12-23 cleanup retired (gone repositories, commands, paths and profile projections; renamed
  projects; removed AIGW and ETHOS subcommands; the `yheng-agent-ethos` account). Every body is
  unchanged and no note was deleted. Record and preimage copy:
  `~/projects/handoffs/2026-12-24-codex-adhoc-corrections/`; store Git commit `74c1aea`.
- Session logs: 1,466 JSONL files, 20.1 GB; `archived_sessions` 6,165 files,
  11.7 GB.

## Hermes memory

- `~/.hermes/memories/MEMORY.md` (3.2 KB) and `USER.md` (340 B), enabled in
  `~/.hermes/config.yaml` (`memory.memory_enabled = true`,
  `memory_char_limit = 2200`, `user_char_limit = 1375`, `provider: omh`).
  Curation uses the `omh-memory-curation` Skill.
- On 2026-12-23 the stale USER.md claim that the single `workstation` command
  is preferred was corrected to match MEMORY.md: the old `agent`/`workstation`
  controllers are removed. Backup:
  `~/projects/handoffs/2026-12-23-memory-cleanup-backups/USER.md.bak`.
- On 2026-12-24 the owner confirmed the 13 `USER.md` statements (「按建议处理」) and `USER.md` was
  reduced to the two Hermes-only ones (340 bytes): consent before changing a deployed Skill or Hermes
  `config.yaml`, and that the owner often leaves choices to the assistant (Hermes's clarify popup
  often times out). Of the other eleven, three already lived in the shared rules, one in the cron job
  (`daily-health-check`, `0 9 * * *`), one was stale and dropped, four became six symphron items
  (G-18, D-244 to D-246, C-40, C-41), and two (host configuration leaves project repositories alone; no
  computer use on desktop apps) were added to `agent-rules/rules/AGENTS.md` on 2026-12-24 (agent-rules
  dev `9af6623`, delivery-limit trims included). Table and backup:
  `~/projects/handoffs/2026-12-24-hermes-user-md/`.
- OMH review queue: the 10 cards pending on 2026-12-23 (one blocked) were reviewed on 2026-12-24 and
  4 were approved (Hermes pre-update snapshot pruning by directory name; the kopia worktree archive
  budget; the Hermes approval prompt being local to the Mac with a 45 s timeout; the nightly backup of
  uncommitted worktree changes), 5 rejected (stale `python3` claim, blocked redacted card, stale
  cua-driver note, dated REA install state, external MCP TypeScript SDK version) and 1 rejected
  on retry (a session summary with no durable fact; `omh memory reject` first refused it with
  `stale_review` although the card revision matched the stored candidate, and a later re-read
  accepted the same decision). The queue was empty after the review.
- Session logs: 61 files, 6.6 MB; `state.db` 492 MB.

## Open items

- Codex: see one delivery in the desktop app; the live turn was `codex exec`.
- Hindsight: the committee advised stopping its model work (131 hours in the 14 days to 2026-12-23) and keeping its
  saving and search. The owner decided on 2026-12-24 00:16 not to stop it for now (「先不停」, D-235), so the local
  consolidation goes on as set. Removal is considered only after 14 days with no message missed and a ledger restore that
  worked.
- Hindsight: the exports made before the clearing, `~/.local/state/hindsight-gateway-20261224/`, were deleted on
  2026-12-28 by the one-time task `hindsight-gateway-exports-20261231` run by hand (161 MB: `export/` with 21 zip
  entries, `backup.log` and three `clear*.log`); the task entry and its folder were then removed.
- Codex: check the cleanup after the next consolidation.
