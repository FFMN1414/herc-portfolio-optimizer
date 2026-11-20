# Handoff 04 — Run manifest and audit gate record

Run: `synthetic-bps20-20261119` (synthetic reuse test, offline inputs only)
Produced by: Independent Auditor (final link of the 3-role chain)
Executed: 2026-11-19 (Asia/Shanghai)
Interpreter: `<PROJECT_ROOT>/.venv/bin/python` (Python 3.13.7) — no global python used.

Fixed shared paths (identical for all three roles):

- PROJECT_ROOT = `<PROJECT_ROOT>`
- RUN_DIR = `<PROJECT_ROOT>/runs/synthetic-bps20-20261119`
- EXPERIMENT_CONFIG = `<RUN_DIR>/experiment.yaml` (`costs.one_way_bps = 20`)
- EXPERIMENT_DATA_DIR = `<PROJECT_ROOT>/examples/synthetic`
- EXPERIMENT_OUT_DIR = `<RUN_DIR>`
- EXPERIMENT_PROCESSED_DIR = `<RUN_DIR>/processed`

## 1. Run identity

| Item | Value | Source |
|---|---|---|
| `costs.one_way_bps` | **20** (rate = 0.0020) | `<RUN_DIR>/experiment.yaml` |
| Config edit proof | run config == `examples/synthetic/experiment.yaml` with `costs.one_way_bps` substituted: **True** (deep YAML comparison, 40 leaf keys) | auditor read-only recheck |
| sha256(`<RUN_DIR>/experiment.yaml`) | `afa34eeacc00277eb81b0857ae812aa55e93e11298cb1d4f1e3e0a6ce081c249` | computed by auditor |
| sha256(`examples/synthetic/experiment.yaml`) | `d867f90350467ab304f3790d20e4f94181f170753565bab1543fce3a63a973e4` | computed by auditor |
| Both verdict JSONs `config_sha256` | `afa34eea…81c249` — **equals the run config hash**, so both audits were bound to this run's config | verdict files |
| Universe / test start | `SIMBANK, SIMCHIP, SIMFOOD, SIMRAIL` / `2024-01-01` | config |
| Rebalance dates (3) | `2024-01-01`, `2024-04-01`, `2024-07-01` | `weights/*.csv` |
| Out-of-sample days | 140 | `metrics/*.json: n_days` |

## 2. Exact commands executed, by role (as recorded in handoffs 01 and 02)

Every invocation ran from `PROJECT_ROOT` with these four variables exported:

```
export EXPERIMENT_CONFIG=<RUN_DIR>/experiment.yaml
export EXPERIMENT_DATA_DIR=<PROJECT_ROOT>/examples/synthetic
export EXPERIMENT_OUT_DIR=<RUN_DIR>
export EXPERIMENT_PROCESSED_DIR=<RUN_DIR>/processed
```

### 2.1 Data Analyst (handoff 01)

```
mkdir -p "<RUN_DIR>/handoff"
cp examples/synthetic/experiment.yaml "<RUN_DIR>/experiment.yaml"
./.venv/bin/python -    # exact-string replacement: count("  one_way_bps: 10\n") == 1 asserted, wrote "  one_way_bps: 20\n"
diff -u examples/synthetic/experiment.yaml "<RUN_DIR>/experiment.yaml" > "<RUN_DIR>/handoff/experiment.yaml.diff"   # exit 1 = differs, as expected
./.venv/bin/python scripts/data_quality.py      -> EXIT_DATA_QUALITY=0
./.venv/bin/python scripts/semantic_embed.py    -> EXIT_SEMANTIC_EMBED=0
```

### 2.2 Portfolio Optimizer (handoff 02)

```
./.venv/bin/python scripts/model_a.py       -> EXIT_model_a=0
./.venv/bin/python scripts/herc.py          -> EXIT_herc=0
./.venv/bin/python scripts/model_c.py       -> EXIT_model_c=0
./.venv/bin/python scripts/cvar_opt.py      -> EXIT_cvar_opt=0
./.venv/bin/python scripts/evaluate_all.py  -> EXIT_evaluate_all=0
```

Sequential, no retries, no edits to `experiment.yaml`, no network access; `n_solver_fallbacks = 0`.

### 2.3 Independent Auditor (this role — actually executed)

```
cd "<PROJECT_ROOT>"
export EXPERIMENT_CONFIG="<RUN_DIR>/experiment.yaml" EXPERIMENT_DATA_DIR="<PROJECT_ROOT>/examples/synthetic" EXPERIMENT_OUT_DIR="<RUN_DIR>" EXPERIMENT_PROCESSED_DIR="<RUN_DIR>/processed"
"<PROJECT_ROOT>/.venv/bin/python" "<PROJECT_ROOT>/scripts/audit_portfolio.py"   -> EXIT_CODE_audit_portfolio=0
"<PROJECT_ROOT>/.venv/bin/python" "<PROJECT_ROOT>/scripts/audit_semantics.py"   -> EXIT_CODE_audit_semantics=0
```

No upstream artifact, weight, metric or config value was modified, and the optimizer was not re-run.

## 3. Audit gate results (verbatim)

| # | Checker | Real process exit code | Verdict string in JSON | Checks | Absolute JSON path |
|---|---|---|---|---|---|
| 1 | `scripts/audit_portfolio.py` | **0** | **`PASS`** | `{"n_pass": 188, "n_fail": 0}` (188 records) | `<RUN_DIR>/verification/verification_report.json` |
| 2 | `scripts/audit_semantics.py` | **0** | **`PASS`** | `{"n_pass": 64, "n_fail": 0}` (64 records) | `<RUN_DIR>/verification/verification_report2.json` |

Console lines, verbatim:

```
verification_report.json: PASS (188 passed, 0 failed)
verification_report2.json: PASS (64 passed, 0 failed)
```

Path note: `scripts/audit_io.py` hardcodes `dest = OUT/"verification"/<filename>`, so with `EXPERIMENT_OUT_DIR = <RUN_DIR>` the verdicts land in `<RUN_DIR>/verification/` (not `<RUN_DIR>/outputs/verification/`). The script was not edited.

Selected check records from the verdict files:

- `verification_report.json`: `raw_to_processed_returns` residual 0.0 (tol 1e-12); `D_fully_invested` 7.771561172376096e-16 (tol 1e-06); `D_long_only` 0.0 (tol 1e-09); `D_turnover` 1.1102230246251565e-16 (tol 1e-08); `D_cost` 2.168404344971009e-19 (tol 1e-08). Largest residual in the file = 1.3120294628521378e-08; FAIL count 0.
- `verification_report2.json`: `zero_blend_equals_price_weights` 0.0 (tol 1e-12); `main_solver_sensitivity_identity` 0.0 (tol 1e-08); `2024-04-01_B_allocation` 5.551115123125783e-17; `2024-04-01_C_0.5_allocation` 5.551115123125783e-17; `2024-04-01_C_0.5_cluster_membership` 0.0 (tol 0.0); `2024-04-01_C_0.5_blended_distance` 1.1102230246251565e-16. Largest residual in the file = 2.220446049250313e-16; FAIL count 0.

## 4. Fee = turnover × 0.0020 — auditor-side spot-check (real numbers)

Artifact: `<RUN_DIR>/metrics/metrics_D.json`, `turnover_schedule`, model **D**, rebalance date **2024-04-01**.

| Quantity | Value |
|---|---|
| `turnover` | `0.12382695422997689` |
| `cost` (fee as fraction of pre-trade wealth) | `0.00024765390845995377` |
| `turnover × 0.002` | `0.00024765390845995377` |
| **absolute residual `cost − 0.002 × turnover`** | **`0.000e+00`** (bitwise identical doubles) |

All 24 rows (8 models × 3 rebalance dates) reproduce the same result: `max |cost − 0.002 × turnover| = 0.000e+00`.

Independent re-derivation from the raw price panel (`<PROJECT_ROOT>/examples/synthetic/raw/prices.csv`) and `weights/weights_D.csv`, not from the metrics tables — rebuild the cash/share ledger, drift holdings, then solve `f = c × Σ|(1−f)w − b|` with a root solver:

| Quantity | Auditor value | Difference vs artifact |
|---|---|---|
| Pre-trade NAV (arbitrary units) | `0.98492122655130521` | — |
| Pre-trade weights b = old/NAV | `[0.1657309826, 0.2241204506, 0.4343631422, 0.1757854246]` | — |
| Solved fee fraction f | `0.00024765390845993274` | `2.103e-17` vs artifact `cost` |
| Turnover measured as Σ\|f·w − old\|/NAV | `0.12382695422997685` | `4.4e-17` vs artifact `turnover` |
| Turnover as f/rate | `0.12382695422996637` | `1.052e-14` (division by 0.002 amplifies the double's rounding only) |

Conclusion: with one-way 20 bps the traded fee equals turnover × 0.0020 exactly in every stored row, and an independent dollar-based ledger reproduces this run's D turnover and fee to `~1e-17`. The identity is per trade; it must **not** be applied to `net_ann_return = gross_ann_return − total_turnover × 0.002`, because fees enter the net wealth path multiplicatively (`scripts/backtest.py`) and `total_turnover` excludes the initial entry trade.

## 5. Disclosures verified from the artifacts (not assumed)

1. **Solver statuses** — `cvar/cvar_solutions_D.json` has 3 records; all `status = "optimal"`, `solver = "CLARABEL"`, `is_optimal = True`, no fallback (key `fallback_used` absent). Record keys are exactly `alpha, cvar_lp, date, dual_budget, dual_long, dual_tail, eta, is_optimal, objective, penalty, solver, status` — **no iteration-count field exists** anywhere in the file; the gap is confirmed, not invented.
2. **Degenerate semantic tie** — sha256: B = C λ0.0 = C λ0.25 = C λ0.5 = `fd2630c4ebec4a18869279d93cc365e40b56dd3f7fa6d0874b8bda13ccdff9ab` (byte-identical); C λ0.75 = `6aa5fee6…7e4bb` and C λ1.0 = `b3385a8a…a795d0f` are distinct. `comparison.json:semantic_effect_C_minus_B` is exactly `0.0` for all seven metrics. The configured λ = 0.5 semantic tilt therefore has no effect on this synthetic hierarchy.
3. **D vs sensitivity control** — sha256(weights_D.csv) = `2abc41371d29cafd753a46376cdd2f3b8da9d801fbb1924c52637af0d0cf11a8` = sha256(`cvar/sensitivity/weights_blend0_alpha0.95.csv`) = sha256(`cvar/sensitivity/weights_blend0.5_alpha0.95.csv`) — consistent with disclosure 2; the α = 0.90 and α = 0.99 files differ.
4. **Config untouched** — only `costs.one_way_bps` differs from `examples/synthetic/experiment.yaml` (see §1); both audit reports hash-pin the run config.

## 6. File inventory — every file that exists in RUN_DIR (48 files)

Only files actually present on disk are listed (authoritative `find`); sizes in bytes.

### 6.1 Data Analyst — 9 files

| Path (relative to `<RUN_DIR>`) | Bytes | Contents |
|---|---|---|
| `experiment.yaml` | 1536 | run config, copy of the example with `one_way_bps: 20` |
| `handoff/experiment.yaml.diff` | 288 | single-hunk diff proving the one-line edit |
| `handoff/01_data-analyst_to_portfolio-optimizer.md` | 9574 | handoff 01 (validation record + commands) |
| `processed/prices_aligned.csv` | 22924 | 270 × 4 validated price panel |
| `processed/returns.csv` | 26276 | 269 × 4 daily returns |
| `data_quality/data_quality.json` | 1265 | validation report, hashes, missing-data rule |
| `semantic/embeddings.json` | 44765 | 4 filing embeddings, 384-dim, with text hashes |
| `semantic/semantic_distances.json` | 4430 | 3 dated 4×4 semantic distance matrices |
| `semantic/audit.json` | 564 | model identity, counts, point-in-time flag, hashes |

### 6.2 Portfolio Optimizer — 35 files

| Path (relative to `<RUN_DIR>`) | Bytes | Contents |
|---|---|---|
| `weights/weights_A.csv` | 126 | 3 × 4 equal-weight targets |
| `weights/weights_B.csv` | 300 | 3 × 4 financial HERC targets |
| `weights/weights_C_lambda0.0.csv` | 300 | C λ=0.00 (byte-identical to B) |
| `weights/weights_C_lambda0.25.csv` | 300 | C λ=0.25 (byte-identical to B) |
| `weights/weights_C_lambda0.5.csv` | 300 | C λ=0.50 (byte-identical to B) |
| `weights/weights_C_lambda0.75.csv` | 302 | C λ=0.75 |
| `weights/weights_C_lambda1.0.csv` | 301 | C λ=1.00 |
| `weights/weights_D.csv` | 302 | D CVaR-anchored targets |
| `metrics/metrics_A.json` | 1380 | A gross/net metrics + turnover schedule |
| `metrics/metrics_B.json` | 1543 | B gross/net + schedule |
| `metrics/metrics_C_lambda0.0.json` | 1302 | C λ=0.00 |
| `metrics/metrics_C_lambda0.25.json` | 1304 | C λ=0.25 |
| `metrics/metrics_C_lambda0.5.json` | 1302 | C λ=0.50 |
| `metrics/metrics_C_lambda0.75.json` | 1314 | C λ=0.75 |
| `metrics/metrics_C_lambda1.0.json` | 1311 | C λ=1.00 |
| `metrics/metrics_D.json` | 1841 | D + formulation, anchor, solver identity, file hashes |
| `metrics/comparison.json` | 4055 | A/B/C/D comparison, ablation, financial-anchor control |
| `metrics/sensitivity_lambda.json` | 1820 | λ grid sweep |
| `metrics/sensitivity_alpha.json` | 1363 | α sweep (0.90 / 0.95 / 0.99) |
| `metrics/gross_wealth.csv` | 12098 | 140 × 4 daily gross wealth |
| `cvar/cvar_solutions_D.json` | 7434 | 3 CVaR solutions with status, objective, duals |
| `cvar/herc_meta_B.json` | 4337 | B HERC tree/split metadata per rebalance |
| `cvar/herc_meta_C_lambda0.0.json` | 4058 | C λ=0.00 metadata |
| `cvar/herc_meta_C_lambda0.25.json` | 4082 | C λ=0.25 metadata |
| `cvar/herc_meta_C_lambda0.5.json` | 4092 | C λ=0.50 metadata |
| `cvar/herc_meta_C_lambda0.75.json` | 4093 | C λ=0.75 metadata |
| `cvar/herc_meta_C_lambda1.0.json` | 4083 | C λ=1.00 metadata |
| `cvar/sensitivity/weights_blend0_alpha0.95.csv` | 302 | financial-anchor CVaR control |
| `cvar/sensitivity/weights_blend0.5_alpha0.9.csv` | 303 | α = 0.90 weights |
| `cvar/sensitivity/weights_blend0.5_alpha0.95.csv` | 302 | α = 0.95 weights |
| `cvar/sensitivity/weights_blend0.5_alpha0.99.csv` | 299 | α = 0.99 weights |
| `figures/cumulative_wealth.png` | 114596 | cumulative gross wealth |
| `figures/lambda_sensitivity.png` | 40277 | Model C λ sensitivity |
| `figures/risk_bars.png` | 24737 | tail risk vs volatility bars |
| `handoff/02_portfolio-optimizer_to_independent-auditor.md` | 21022 | handoff 02 (artifacts, commands, disclosures) |

### 6.3 Independent Auditor — 3 files

| Path (relative to `<RUN_DIR>`) | Bytes | Contents |
|---|---|---|
| `verification/verification_report.json` | 29961 | audit 1 verdict: `PASS`, 188/188 checks, exit 0 |
| `verification/verification_report2.json` | 10689 | audit 2 verdict: `PASS`, 64/64 checks, exit 0 |
| `handoff/04_run_manifest.md` | this file | run manifest + audit gate record |

### 6.4 Shared evidence log — 1 file

| Path (relative to `<RUN_DIR>`) | Bytes | Contents |
|---|---|---|
| `logs/run_log.jsonl` | 1449 | 12 lines appended by `common.log`: Data Analyst 2 (`data_quality`, `semantic_embed`), Portfolio Optimizer 10 (`model_a`, `model_b`, `model_c` ×6, `model_d`, `evaluate`) |

## 7. Scope declaration

Executed by this role: `scripts/audit_portfolio.py` and `scripts/audit_semantics.py` with the run's four `EXPERIMENT_*` variables, read-only inspection of the produced artifacts and raw inputs, an independent fee/turnover ledger re-derivation, and this manifest. Not executed: any acquisition, validation, model, optimizer or evaluation script; the optimizer was not re-run. No weight, metric, config or upstream data file was modified; the only files this role wrote are the two verdict JSONs under `<RUN_DIR>/verification/` and this manifest.