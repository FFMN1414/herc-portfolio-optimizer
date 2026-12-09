# Portfolio skills v1.2.1 — community review

The public starting point for the earlier review was commit [9fa5039](https://github.com/FFMN1414/herc-portfolio-optimizer/commit/9fa5039639bc29845169a5a6c33d735f8f8f9b89). This release supplies a corrected version of both skills and its own pair of tested ZIPs. The checksums below identify those exact archives. The earlier private ZIPs were unavailable for byte comparison.

| Release ZIP | SHA-256 |
|---|---|
| herc-cvar-portfolio-swarm.zip | 477c6a52cbf03cc1ded2e534c5ee8db80e84632a7585e0bba20b5c6ccb8fa40c |
| portfolio-backtest-audit.zip | 52f78d5ccd6fc5207348f3bf481069535a19f25c06f110745ff5f30efc4d0e17 |

## Clean installation and replay

Tests used CPython 3.12.16 on Linux. WorkSwarm 0.2.10 and 0.2.9 were installed into separate new environments. Each version imported the two release ZIPs into an empty workspace through its local ZIP-upload handler, read all four bilingual display fields, and ran the examples from the installed auditor. The WorkSwarm Team Skill validator reported zero warnings and errors for both versions. These were programmatic tests of the installed WorkSwarm backend. No desktop chat or paid model call was used. The HERC calculations ran with the project's pinned Python dependencies in a third clean environment.

| Test | Observed outcome |
|---|---|
| WorkSwarm 0.2.10 / 0.2.9 | Both ZIPs imported on each version. [0.2.10 output](ws0210-result.txt) · [0.2.9 output](ws029-result.txt) |
| Portfolio optimizer | Four synthetic strategies. Portfolio audit 293/293 and semantic audit 77/77. [Joint result](clean-replay/summary.json) |
| File binding | Independently rehashed all 50 inputs and outputs. Both reports and the summary identify the SHA-256 of the [saved manifest](clean-replay/verification/artifact_manifest.json). |
| Regression suite | 67 passed. Coverage includes stale, changed and legacy artifacts, changes during verification, both report orders and frozen child-process configuration. |
| Standalone auditor | Published holding example PASS, ending NAV 500. Correct fee ledger PASS, ending NAV 9,000. Omitted-fee ledger FAIL as expected on 2024-01-03, claimed 10,100 and reconstructed 9,900. |

The audit manifest covers the saved configuration, raw and semantic inputs, processed tables, weights, certificates, and results. Each auditor fingerprints the files before and after checking. The gate requires both reports to identify the same manifest and checks the exact comparison bytes that it publishes. Children read the saved config snapshot. The manifest identifies the inputs used for a run. It cannot establish data authenticity or calendar completeness, detect missing unscheduled rebalances, prove signal availability, or establish profitability. [Scope and examples](portfolio-backtest-audit/proposal.md)

## Reproduce

From the tagged source checkout, with both release ZIPs in a directory called packages:

```sh
python3 -m venv .ws
.ws/bin/python -m pip install workswarm==0.2.10
.ws/bin/python docs/community/verify_workswarm.py packages

python3 -m venv .finance
.finance/bin/python -m pip install -r requirements.lock
.finance/bin/python -m pytest -q
.finance/bin/python scripts/run.py --config examples/synthetic/experiment.yaml --data examples/synthetic --out runs/community-replay
```

Use an empty output directory. For the standalone auditor alone, extract its ZIP and run `python3 examples/check_examples.py` from the skill directory. Use the HERC Team Skill with the matching source checkout, which provides its runner and example data.
