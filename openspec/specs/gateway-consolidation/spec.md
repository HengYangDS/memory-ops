# gateway-consolidation Specification

## Purpose

The daily Hindsight gateway consolidation runs on a gateway model through the host's Claude
Code login path.

## Requirements

### Requirement: Gateway model names the Claude Code Haiku alias

The gateway configuration SHALL name `claude-code-haiku-5-5` as its consolidation model, the
Suhe.AI gateway alias that reaches the Anthropic-native path, not `claude-haiku-5-5`, which the
same gateway routes to Bedrock.

#### Scenario: Gateway configuration names the alias

- **WHEN** `hindsight/hindsight-gateway.toml` is read
- **THEN** its `model` is `claude-code-haiku-5-5`
