## Context

`docs/mechanisms.md` `## Hindsight` carries dated factual bullets on the Hindsight mechanisms.
The audit session reported on 2027-01-02: the owner asked for power-loss protection for the pg0
database; `HINDSIGHT_API_DATABASE_URL` in `~/.hindsight/profiles/coding-agent.env` line 1028
changed from `pg0://hindsight-embed-coding-agent?fsync=on` to
`pg0://hindsight-embed-coding-agent?fsync=on&wal_sync_method=fsync_writethrough`, with a backup
`coding-agent.env.bak-20270102-pre-walsync`; the API restarted at 11:54:02 and `pg_settings`
confirms the settings.

## Goals / Non-Goals

Goals: the record states the failure, the recovery, the new setting, why it is needed on macOS,
how it was verified, that recovery after a real power loss was not tested, and that the setting
is lost if the env file is rewritten.
Non-goals: changing configuration or code, or recording the kopia and words-audit events of the
same morning here.

## Decisions

- Verified before writing: the env line, the backup file, the `pg_settings` values and the API
  process were read directly; the bullet is placed before the undated "What the backlog delays"
  entry.

## Risks / Trade-offs

None; a record only.
