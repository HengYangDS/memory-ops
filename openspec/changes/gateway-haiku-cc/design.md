# Design

## Context

See proposal.md - Why. The gateway passes `model` from `hindsight-gateway.toml` straight to
Hindsight's `claude-code` provider, which hands it to the Claude Code CLI.

## Goals / Non-Goals

Goals: the gateway's consolidation calls complete on the gateway model without the Bedrock
validation error. Non-goals: changing the gateway code, the cost limits, the schedule, or the
local fallback.

## Decisions

- Use the gateway's own alias `claude-code-haiku-5-5` instead of `claude-haiku-5-5`. The two
  names reach different upstreams through the same Suhe.AI base URL: the plain name answers
  with a Bedrock message id (`msg_bdrk_…`) and fails on an empty `tools` list; the Claude Code
  alias answers with an Anthropic message id and a normal reply. The alias is the name the
  desktop app's model list already uses for the same model.
- Change only the configuration value: the gateway's assertion compares the provider's model
  with `cfg["model"]`, so both move together.

## Risks / Trade-offs

- The alias is outside Anthropic's official model names, so the Claude Code CLI logs
  `[claude-code:unrecognized_model]`; the call still returns usage and text, and the desktop
  app already runs on the same aliases.
- The gateway is proven by the next daily run; until then the change is a configuration edit
  whose acceptance is a direct provider call.
