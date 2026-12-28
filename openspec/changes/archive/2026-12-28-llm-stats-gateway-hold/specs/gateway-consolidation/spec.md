# gateway-consolidation

## Purpose

The daily Hindsight gateway consolidation runs on a gateway model through the host's Claude
Code login path.

## ADDED Requirements

### Requirement: Usage audit honours the gateway hold before reporting a stall

`hindsight/llm_stats.py` SHALL NOT report a consolidation stall while the slice job's own
gateway hold rule reports that the gateway holds consolidation.

#### Scenario: Held by a healthy gateway run

- **WHEN** the gateway state says the last run finished ok within the hold and no consolidation call happened in six hours while older facts wait
- **THEN** `llm_stats.py` exits 0

#### Scenario: Not held

- **WHEN** the gateway state is missing, failed or past the hold and no consolidation call happened in six hours while older facts wait
- **THEN** `llm_stats.py` exits 1 with the stall reason
