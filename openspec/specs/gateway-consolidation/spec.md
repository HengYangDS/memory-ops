# gateway-consolidation Specification

## Purpose

The daily Hindsight gateway consolidation runs on a gateway model through the host's Claude
Code login path.

## Requirements

### Requirement: Gateway model names the Claude Code Haiku alias

The gateway configuration SHALL name `claude-code-haiku-5-5` as its consolidation model, the
Suhe.AI gateway alias that reaches the Anthropic-native path, not `claude-haiku-5-5`, which the
same gateway routes to Bedrock. The operating record in `docs/mechanisms.md` SHALL name the
same model.

#### Scenario: Gateway configuration names the alias

- **WHEN** `hindsight/hindsight-gateway.toml` is read
- **THEN** its `model` is `claude-code-haiku-5-5` and `docs/mechanisms.md` names the same model

### Requirement: Usage audit honours the gateway hold before reporting a stall

`hindsight/llm_stats.py` SHALL NOT report a consolidation stall while the slice job's own
gateway hold rule reports that the gateway holds consolidation.

#### Scenario: Held by a healthy gateway run

- **WHEN** the gateway state says the last run finished ok within the hold and no consolidation call happened in six hours while older facts wait
- **THEN** `llm_stats.py` exits 0

#### Scenario: Not held

- **WHEN** the gateway state is missing, failed or past the hold and no consolidation call happened in six hours while older facts wait
- **THEN** `llm_stats.py` exits 1 with the stall reason
