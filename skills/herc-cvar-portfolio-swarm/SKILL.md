---
name: herc-cvar-portfolio-swarm
version: "1.2.1"
kind: swarm-skill
description: |
  Builds and independently audits HERC portfolio allocations with optional business-semantic clustering and CVaR tail-risk optimization on public price data and SEC 10-K text.
  Use when a user wants a reproducible, verifiable long-only portfolio comparison (equal-weight, HERC, semantic HERC, CVaR) with machine-checked outputs.
  Not for live trading, paid data feeds, shorting/leverage mandates, or performance forecasting.
roles:
  - id: data-analyst
    kind: ai_agent
    purpose: Fetches and validates adjusted price data and point-in-time SEC 10-K business descriptions; emits audited distance matrices.
    skills: []
    tools: [python]
  - id: optimizer
    kind: ai_agent
    purpose: Builds Models A-D (equal weight, HERC, semantic HERC, CVaR-anchored) and records every solver status and weight file.
    skills: []
    tools: [python]
  - id: auditor
    kind: ai_agent
    purpose: Re-verifies all numbers with an independent implementation (constraints, CVaR, KKT, semantic matrices) and writes a machine-readable verdict.
    skills: []
    tools: [python]
---

# HERC + CVaR Portfolio Swarm

Run from the checkout root containing `scripts/run.py`. Use `python scripts/run.py --out runs/main` for the integrated workflow. In a WorkSwarm team, execute the handoffs in `workflow.md` and keep the resulting path from each role.

## Workflow

1. Leader reads the user's configuration (universe, dates, test split, constraints).
2. Data Analyst produces validated prices, a data-quality report, and
   point-in-time semantic distance matrices.
3. Optimizer produces Models A, B, C (lambda grid), D with weights, metrics and
   solver details.
4. Auditor independently checks portfolio paths, weights, tail metrics, distances and solver certificates and emits a PASS/FAIL verdict.
5. Leader reports only verified numbers; any FAIL blocks delivery until fixed.

## Roles

| id | Motto (see roles/) | Writes |
|---|---|---|
| data-analyst | data and filing dates are facts | `data/**`, `outputs/data_quality/**`, `outputs/semantic/**` |
| optimizer | distances to allocations, every solver number kept | `outputs/weights/**`, `outputs/metrics/**`, `outputs/cvar/**` |
| auditor | numbers are guilty until independently proven | Audit reports under `verification/` and the joint `summary.json` in the run directory |

## Files

| File | Purpose |
|---|---|
| `roles/data-analyst.md` | Role contract: inputs, gates, schema |
| `roles/optimizer.md` | Role contract: models, solver rules, schema |
| `roles/auditor.md` | Role contract: independent checks, verdict schema |
| `workflow.md` | Mermaid topology, step/gate details, acceptance criteria |
| `bind.md` | Resource limits, behavioral constraints, failure handling |
| `dependencies.yaml` | Role-to-tool mapping |

## Minimal contract

Inputs: tickers, observation window, test start, rebalance months, constraints
(long-only, fully invested), CVaR alpha, semantic blend lambda grid.
Outputs: per-model weight CSVs, gross and net metrics, audit JSONs and figures.
Checks: weights sum to 1 (1e-6), long-only (1e-9), independent CVaR match (1e-6),
KKT stationarity (1e-4), point-in-time filing discipline, lambda=0 equals
financial HERC.

## Known limitations

- Free data only (yfinance, SEC EDGAR); no paid feeds.
- The semantic embedding model is a fixed local transformer; embeddings are
  computed at analysis time on historical texts (documented limitation).
- HERC is a deterministic heuristic, not a convex optimum; realized branch risk
  contributions are not expected to be equal.
- Results are historical simulations, not forecasts.