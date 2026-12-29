## Context

`missing()` matches a typed message to the ledger by `key()` = agent, session, message id,
timestamp, index, with one alias for Codex messages stored under their completed item id. A
forked Claude Code session has the parent's records with the same message id and timestamp but
its own session id.

## Goals / Non-Goals

Goals: a copied message already stored under the parent session is not reported missed.
Non-goals: changing what the audit counts as typed or in scope; recovering the two words typed
in the fork itself that the ledger never received.

## Decisions

- Keep a second index of the ledger by (agent, message id, timestamp, index) and match a message
  by it when its exact key is not found and its message id is set. Entries are consumed so one
  stored message answers for one message only.

## Risks / Trade-offs

Two different agents' messages with the same id and time would match; ids are per-client uuids
and the agent is part of the index, so this does not happen in practice.
