# Portfolio workflow

## Overview

```mermaid
flowchart TD
    A["Validate inputs and select filings"] --> B["Compute allocations and returns"]
    B --> C["Rebuild risk metrics and verify certificates"]
    C --> D{"Both audits pass?"}
    D -->|Yes| E["Release run results"]
    D -->|No| B
```

## Detailed Steps

1. The leader identifies the checkout root and specifies one configuration, data root and new output folder. Pass identical absolute paths for `EXPERIMENT_CONFIG`, `EXPERIMENT_DATA_DIR`, `EXPERIMENT_OUT_DIR` and `EXPERIMENT_PROCESSED_DIR` to each role. Set the last to the output folder's `processed` subdirectory.
2. The data analyst runs `scripts/data_quality.py` and `scripts/semantic_embed.py`. For a live acquisition run `scripts/fetch_data.py` before validation and `scripts/semantic_fetch.py` before embedding. Hand the dated matrices and validated returns to the optimizer.
3. The optimizer runs the five model and evaluation commands named in its role contract. Hand the saved weights, dual variables, turnover and figure data to the auditor.
4. The auditor runs both independent checkers and supplies the JSON verdicts. Record actual invocations and file handoffs when operating as a team. The leader can read the comparison once both verdicts pass.

## Acceptance Criteria

Every configured ticker has a processed price series and a suitable prior filing. The main cases allow quarterly holdings to drift. Zero semantic weight reproduces price-only HERC. Both checkers must return zero and record PASS in the chosen directory. See the repository README for the equivalent single-command execution and second case.
