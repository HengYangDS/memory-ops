# Switch the gateway consolidation to Suhe.AI's Claude Code Haiku alias

## Why

The 2026-12-26 05:40 gateway run ended `bank failed`: 9 of 428 calls failed with
`ValidationException: tools: List should have at least 1 item after validation, not 0` from
Bedrock Runtime, because the Suhe.AI gateway routes the model name `claude-haiku-5-5` to
Bedrock, which rejects the empty tool list the Claude Code provider sends. The same gateway's
own model list offers `claude-code-haiku-5-5` (Suhe.AI · Claude Haiku 5.5 · CC), which routes
to the Anthropic-native path: a direct Claude Code provider call with it returned a normal
reply.

## What Changes

- `hindsight/hindsight-gateway.toml`: `model` becomes `claude-code-haiku-5-5`, with its comment
  updated.

## Capabilities

### New Capabilities

- `gateway-consolidation`: the daily Hindsight gateway consolidation names the Suhe.AI Claude
  Code Haiku alias as its model.

### Modified Capabilities

None.

## Impact

`hindsight/hindsight-gateway.toml` only; the gateway code, cost, schedule and the local
fallback are unchanged.
