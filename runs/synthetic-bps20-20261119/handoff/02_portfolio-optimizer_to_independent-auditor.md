# Handoff 02 — Portfolio Optimizer → Independent Auditor

Run: `synthetic-bps20-20261119` (synthetic reuse test, offline inputs only)
Role executed: Portfolio Optimizer (Models A/B/C/D construction, gross & net evaluation, turnover schedules, solver records)
Executed: 2026-11-19 (Asia/Shanghai); artifacts wrote `generated_utc` = 2026-11-18T17:26:56.714539+00:00
Interpreter: `<PROJECT_ROOT>/.venv/bin/python` (Python 3.13.7)
Upstream input consumed as-is: `handoff/01_data-analyst_to_portfolio-optimizer.md` + the artifacts it lists. Nothing upstream was re-derived, edited or repaired.

## 0. Fixed shared paths used (identical for all three roles)

- PROJECT_ROOT = `<PROJECT_ROOT>`
- PYTHON = `<PROJECT_ROOT>/.venv/bin/python`
- RUN_DIR = `<PROJECT_ROOT>/runs/synthetic-bps20-20261119`
- EXPERIMENT_CONFIG = `<RUN_DIR>/experiment.yaml` (`costs.one_way_bps = 20`, unchanged by me)
- EXPERIMENT_DATA_DIR = `<PROJECT_ROOT>/examples/synthetic`
- EXPERIMENT_OUT_DIR = `<RUN_DIR>`
- EXPERIMENT_PROCESSED_DIR = `<RUN_DIR>/processed`

## 1. Artifacts produced (absolute path, description, shape, bytes, sha256)

All paths below are absolute under `<RUN_DIR> = <PROJECT_ROOT>/runs/synthetic-bps20-20261119`.

### 1.1 Weights (quarterly targets; 3 rows = rebalance dates `2024-01-01, 2024-04-01, 2024-07-01`; 4 columns `SIMBANK, SIMCHIP, SIMFOOD, SIMRAIL`)

| Path | Model | Shape | Bytes | sha256 |
|---|---|---|---|---|
| `<RUN_DIR>/weights/weights_A.csv` | A equal weight | 3 × 4 | 126 | `b2a309eb97ce6405b7c8924548c8179b7da6369dbc942a2f1506c9e43bfa2d66` |
| `<RUN_DIR>/weights/weights_B.csv` | B financial HERC | 3 × 4 | 300 | `fd2630c4ebec4a18869279d93cc365e40b56dd3f7fa6d0874b8bda13ccdff9ab` |
| `<RUN_DIR>/weights/weights_C_lambda0.0.csv` | C semantic HERC λ=0.00 (zero-semantic case) | 3 × 4 | 300 | `fd2630c4ebec4a18869279d93cc365e40b56dd3f7fa6d0874b8bda13ccdff9ab` |
| `<RUN_DIR>/weights/weights_C_lambda0.25.csv` | C semantic HERC λ=0.25 | 3 × 4 | 300 | `fd2630c4ebec4a18869279d93cc365e40b56dd3f7fa6d0874b8bda13ccdff9ab` |
| `<RUN_DIR>/weights/weights_C_lambda0.5.csv` | C semantic HERC λ=0.50 (configured case) | 3 × 4 | 300 | `fd2630c4ebec4a18869279d93cc365e40b56dd3f7fa6d0874b8bda13ccdff9ab` |
| `<RUN_DIR>/weights/weights_C_lambda0.75.csv` | C semantic HERC λ=0.75 | 3 × 4 | 302 | `6aa5fee6da00417f4a0cf6b60fe2e2f5efa5ae7204dbabaef098c5ea5067e4bb` |
| `<RUN_DIR>/weights/weights_C_lambda1.0.csv` | C semantic HERC λ=1.00 | 3 × 4 | 301 | `b3385a8af3ebbeb6eaaf555087b010fa4a12db5eb207f2099cbcb3536a795d0f` |
| `<RUN_DIR>/weights/weights_D.csv` | D CVaR-anchored (α=0.95, semantic λ=0.5 anchor, penalty 0.5) | 3 × 4 | 302 | `2abc41371d29cafd753a46376cdd2f3b8da9d801fbb1924c52637af0d0cf11a8` |

Weight values, `2024-07-01` row, full precision (earlier two rows are in the CSVs; hashes above pin the files):

- A: `SIMBANK 0.25, SIMCHIP 0.25, SIMFOOD 0.25, SIMRAIL 0.25`
- B / C λ∈{0,0.25,0.5} (byte-identical files): `SIMBANK 0.46389505, SIMCHIP 0.2008892, SIMFOOD 0.16323827, SIMRAIL 0.17197749`
- C λ∈{0.75, 1.0}: `SIMBANK 0.20888157, SIMCHIP 0.2144778, SIMFOOD 0.3930302, SIMRAIL 0.18361043`
- D: `SIMBANK 0.46138523, SIMCHIP 0.21461562, SIMFOOD 0.15644412, SIMRAIL 0.16755502`

### 1.2 Metrics (gross and net kept in separate objects inside each file)

| Path | Contents | Bytes | sha256 |
|---|---|---|---|
| `<RUN_DIR>/metrics/metrics_A.json` | A gross + net metrics + turnover schedule | 1380 | `787c814f069bc35e05701a296a08112dd122bc05a7c1daba5d2af86d53af9e4c` |
| `<RUN_DIR>/metrics/metrics_B.json` | B gross + net | 1543 | `633113898ba286b8d71e23e4ac26a4fc45eaf3aaac91bcdd1f95acb1aaf757ad` |
| `<RUN_DIR>/metrics/metrics_C_lambda0.0.json` | C λ=0.00 | 1302 | `426191307daba25e4f754c43e5d996c256d5aa6dcd8dd63e90c1c9b45ad03792` |
| `<RUN_DIR>/metrics/metrics_C_lambda0.25.json` | C λ=0.25 | 1304 | `cb07b019e208aa981af69b173381ba89707c9e2b48a33c7b3426abcca1652171` |
| `<RUN_DIR>/metrics/metrics_C_lambda0.5.json` | C λ=0.50 | 1302 | `e223f5087479a78e8d52281170627409fc23843f2bbc9ca8b363c4ae84ea5dff` |
| `<RUN_DIR>/metrics/metrics_C_lambda0.75.json` | C λ=0.75 | 1314 | `9c982b8b44247e701e56c547dd7c340e109f42a8c456f35cb73a246df9dde7b7` |
| `<RUN_DIR>/metrics/metrics_C_lambda1.0.json` | C λ=1.00 | 1311 | `575f987e599c9667e2464b231ba0942d801e85d3fa852069c63ae1e4a09abc07` |
| `<RUN_DIR>/metrics/metrics_D.json` | D + formulation + anchor + solver identity + `files` hashes | 1841 | `8f2b5384dd789d001336e72c96076bd51efa5f58c9352360ce2a7483c05f698c` |
| `<RUN_DIR>/metrics/comparison.json` | A/B/C/D comparison, ablation, sensitivity summary, financial-anchor CVaR control | 4055 | `0ecfb4b2b8b21963e12bf6b0db4be8dbb6b991ee5fc64112749c43d9348eb8d4` |
| `<RUN_DIR>/metrics/sensitivity_lambda.json` | λ grid sweep record (0.0 / 0.25 / 0.5 / 0.75 / 1.0) | 1820 | `5ca92ccf6ec37d1ca27c9d7bd66902acf62ede994962420d83597f1db0d03089` |
| `<RUN_DIR>/metrics/sensitivity_alpha.json` | α sweep (0.90 / 0.95 / 0.99) | 1363 | `6aad345ba739d81429ee94e608588a4e7aa05dfa93f4fcf18865890cbcddcefc` |
| `<RUN_DIR>/metrics/gross_wealth.csv` | Daily gross wealth, 140 × 4 columns `A_equal_weight, B_herc_financial, C_semantic_lambda0.5, D_semantic_cvar` | 12098 | `a2c8b7acb2bdb4d9e8f169de91c75b85374ce5df9275ee7eed3f02b806bb1fc6` |

### 1.3 Solver / CVaR outputs

| Path | Contents | Bytes | sha256 |
|---|---|---|---|
| `<RUN_DIR>/cvar/cvar_solutions_D.json` | Per-rebalance CVaR solutions: `status`, `solver`, `objective`, `cvar_lp`, `eta`, `alpha`, `penalty`, `is_optimal`, `dual_budget`, `dual_long`, `dual_tail` (3 records) | 7434 | `ad2f5d87fe3880e578dccc55cb7c56a55cab742bc8f53e24709e92c5fef9cd17` |
| `<RUN_DIR>/cvar/herc_meta_B.json` | B HERC metadata per rebalance: window, `n_obs`, financial distance matrix, seriation `order`, `linkage_method=average`, `n_clusters`, `clusters`, `splits` (with left/right risk and share), linkage steps | 4337 | `a6cb1afdbb75290e2a8292ffaeb31ec133edc8514a9b5c354633e2634bce4253` |
| `<RUN_DIR>/cvar/herc_meta_C_lambda0.0.json` | C λ=0.00 | 4058 | `28f27c8a82ddab3ecd333c796abb560ee3bee2084c3266c4544b7fdce713ec49` |
| `<RUN_DIR>/cvar/herc_meta_C_lambda0.25.json` | C λ=0.25 | 4082 | `618c93c24f2d5ca189daf7182a84bcb2c3712b1f6d83a99e5439e89968c312e3` |
| `<RUN_DIR>/cvar/herc_meta_C_lambda0.5.json` | C λ=0.50 | 4092 | `80f3e91770ba5f6d6c061081b10ac450e8a4d52f37446e94aa420a240315176a` |
| `<RUN_DIR>/cvar/herc_meta_C_lambda0.75.json` | C λ=0.75 | 4093 | `cfec4b8a50754d0c40e591d0aa034a4ae833126bd024e81fd994c1fe33eb1ef6` |
| `<RUN_DIR>/cvar/herc_meta_C_lambda1.0.json` | C λ=1.00 | 4083 | `82e0ddf3d29231f7acc880d87513cc945efd7c0475fcd21b4302b5aa581a1c1b` |
| `<RUN_DIR>/cvar/sensitivity/weights_blend0_alpha0.95.csv` | D control, α=0.95, financial anchor (blend 0) | 3 × 4, 302 | `2abc41371d29cafd753a46376cdd2f3b8da9d801fbb1924c52637af0d0cf11a8` |
| `<RUN_DIR>/cvar/sensitivity/weights_blend0.5_alpha0.9.csv` | α=0.90 | 3 × 4, 303 | `7528cb7c7f22ba9a9cdd459aefc26fb83b3a75522f83d6429f630ae0d8a0c980` |
| `<RUN_DIR>/cvar/sensitivity/weights_blend0.5_alpha0.95.csv` | α=0.95 | 3 × 4, 302 | `2abc41371d29cafd753a46376cdd2f3b8da9d801fbb1924c52637af0d0cf11a8` |
| `<RUN_DIR>/cvar/sensitivity/weights_blend0.5_alpha0.99.csv` | α=0.99 | 3 × 4, 299 | `0e67f8aa57f7d61fe619c99a74bda16ba07d1f15339e11b8694b0b2ae9a648d7` |

### 1.4 Figures

`<RUN_DIR>/figures/cumulative_wealth.png` (114596 B, `a600afd7…aa746`), `<RUN_DIR>/figures/lambda_sensitivity.png` (40277 B, `b09fd914…57926`), `<RUN_DIR>/figures/risk_bars.png` (24737 B, `78082df3…215659`).

`<RUN_DIR>/logs/run_log.jsonl` (1449 B) was appended by `common.log` with one line per stage (analyst + optimizer stages).

## 2. Exact commands executed (in order), with env vars

Every invocation ran from `PROJECT_ROOT` with these four variables exported:

```
export EXPERIMENT_CONFIG=<RUN_DIR>/experiment.yaml
export EXPERIMENT_DATA_DIR=<PROJECT_ROOT>/examples/synthetic
export EXPERIMENT_OUT_DIR=<RUN_DIR>
export EXPERIMENT_PROCESSED_DIR=<RUN_DIR>/processed
```

```
cd "<PROJECT_ROOT>"
./.venv/bin/python scripts/model_a.py       -> EXIT_model_a=0
./.venv/bin/python scripts/herc.py          -> EXIT_herc=0
./.venv/bin/python scripts/model_c.py       -> EXIT_model_c=0
./.venv/bin/python scripts/cvar_opt.py      -> EXIT_cvar_opt=0
./.venv/bin/python scripts/evaluate_all.py  -> EXIT_evaluate_all=0
```

All five exited 0; the run was sequential in that order with no retries, no edits to `experiment.yaml`, and no network access. Console lines (verbatim):

- `[model_a] OOS 140 days; gross ES=0.018561 ann_ret=-16.4586%`
- `[model_b] OOS 140 days; gross ES=0.019834 ann_ret=-16.7102%`
- `[model_c] lambda=0.0: ES=0.019834 … 0.25: ES=0.019834 … 0.5: ES=0.019834 … 0.75: ES=0.020032 … 1.0: ES=0.020032 … grid done`
- `[model_d] OOS 140 days; gross ES=0.019822 ann_ret=-16.4411%; fallbacks=0`
- `[evaluate] comparison + ablation + sensitivities + figures written`

Read-only verification reads (no files modified) were run afterwards with the same interpreter: weight row sums / min entry, `cvar_solutions_D.json` statuses and dual fields, `cost − turnover × 0.002` residuals, gross-vs-net annualized return differences, and sha256/size/shape of every artifact in §1.

## 3. Solver outputs — real statuses, not assumed

`cvar/cvar_solutions_D.json` contains exactly 3 records (keys: `solutions`). Record keys present are precisely: `alpha, cvar_lp, date, dual_budget, dual_long, dual_tail, eta, is_optimal, objective, penalty, solver, status`.

| Rebalance date | `status` | `solver` | `is_optimal` | `objective` | `cvar_lp` | `eta` |
|---|---|---|---|---|---|---|
| 2024-01-01 | `optimal` | `CLARABEL` | recorded in file | 0.013765338193548483 | 0.01373463003132203 | 0.009949653337297904 |
| 2024-04-01 | `optimal` | `CLARABEL` | recorded in file | 0.012736878992162933 | — | — |
| 2024-07-01 | `optimal` | `CLARABEL` | recorded in file | 0.021056456153799925 | — | — |

- `n_solver_fallbacks = 0` (also printed by the script as `fallbacks=0`). No fallback occurred, so there is no fallback to disclose.
- **Iteration counts are NOT recorded in this run's solver artifact.** The solution records contain no iteration/counter field — I am stating that gap rather than inventing a number. If the audit requires iteration counts, they are absent from `cvar_solutions_D.json` by construction.
- Dual variables are present: `dual_budget` (scalar equality-constraint multiplier), `dual_long` (per-asset long-only multipliers), `dual_tail` (per-scenario tail multipliers, one entry per training-window observation). Exact values are in the JSON; the tail and long vectors are dense and are not reproduced here.

HERC stages (B and C) are deterministic, solver-free decompositions: `cvar/herc_meta_*.json` record window bounds, `n_obs` (63 for the 2024-01-01 window: 2023-10-04 … 2023-12-29), the distance matrix, average-linkage order, cluster split and left/right risk shares for every rebalance date — there is no solver status to report for those two models, and none is claimed.

## 4. Per-model metrics summary — `costs.one_way_bps = 20` (0.002 one-way), OOS `n_days = 140`

`g_` = gross, `n_` = net. Values below are rounded to 6 dp; full precision is in the JSON files named in §1.2.

| Model | g_cvar95 | g_ann_ret | g_maxDD | g_ann_vol | g_sharpe | g_hhi | n_cvar95 | n_ann_ret | n_maxDD | n_ann_vol | n_sharpe | n_hhi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A equal weight | 0.018561 | -0.164586 | -0.127146 | 0.127125 | -1.3508 | 0.250000 | 0.018561 | -0.167763 | -0.127197 | 0.127133 | -1.3807 | 0.250000 |
| B financial HERC | 0.019834 | -0.167102 | -0.133564 | 0.133563 | -1.3020 | 0.300473 | 0.019834 | -0.172082 | -0.134543 | 0.133469 | -1.3479 | 0.300473 |
| C λ=0.00 | 0.019834 | -0.167102 | -0.133564 | 0.133563 | -1.3020 | 0.300473 | 0.019834 | -0.172082 | -0.134543 | 0.133469 | -1.3479 | 0.300473 |
| C λ=0.25 | 0.019834 | -0.167102 | -0.133564 | 0.133563 | -1.3020 | 0.300473 | 0.019834 | -0.172082 | -0.134543 | 0.133469 | -1.3479 | 0.300473 |
| C λ=0.50 (configured) | 0.019834 | -0.167102 | -0.133564 | 0.133563 | -1.3020 | 0.300473 | 0.019834 | -0.172082 | -0.134543 | 0.133469 | -1.3479 | 0.300473 |
| C λ=0.75 | 0.020032 | -0.162396 | -0.129941 | 0.132959 | -1.2662 | 0.289153 | 0.020032 | -0.166004 | -0.130113 | 0.132966 | -1.2985 | 0.289153 |
| C λ=1.00 | 0.020032 | -0.162396 | -0.129941 | 0.132959 | -1.2662 | 0.289153 | 0.020032 | -0.166004 | -0.130113 | 0.132966 | -1.2985 | 0.289153 |
| D CVaR-anchored | 0.019822 | -0.164411 | -0.133094 | 0.133544 | -1.2781 | 0.300288 | 0.019822 | -0.169529 | -0.134105 | 0.133452 | -1.3250 | 0.300288 |

`cvar95_daily` is a positive loss magnitude (ES at 95%); `max_drawdown` is negative. `comparison.json` ablation records `semantic_effect_C_minus_B` = exactly 0.0 for every metric and `cvar_effect_D_minus_C` = {cvar95 -1.1441188700889171e-05, maxDD +0.0004700795324608098, ann_vol -1.857801807439441e-05, ann_ret +0.0026916129230806496, sharpe +0.02394260330179354, turnover +0.041086499543088184, hhi -0.00018448116731584197}.

## 5. Turnover and cost schedule — full precision, every model

Definition in force (`scripts/backtest.py`): turnover = (gross purchases + sales) / wealth before trading; `rate = cost_bps / 10000 = 20/10000 = 0.002`; `fee = turnover × rate`; net daily return = `(1 + gain) × (1 − fee) − 1`. `total_turnover` in the metrics files = sum of the schedule **excluding the initial entry trade** (`turnover.iloc[1:]`), i.e. it is the rebalancing-only turnover, not the inclusive figure — the auditor should apply the same convention or expect a 0.998003992015968 offset.

| Model | Date | turnover (17 sig digits) | cost (17 sig digits) | cost − turnover×0.002 |
|---|---|---|---|---|
| A | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| A | 2024-04-01 | 0.030608823875237723 | 6.1217647750475443e-05 | 0.000e+00 |
| A | 2024-07-01 | 0.028790193959155996 | 5.7580387918311996e-05 | 0.000e+00 |
| B | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| B | 2024-04-01 | 0.10109697680040908 | 0.00020219395360081816 | 0.000e+00 |
| B | 2024-07-01 | 0.56526014969527705 | 0.0011305202993905541 | 0.000e+00 |
| C λ=0.00 | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| C λ=0.00 | 2024-04-01 | 0.10109697680040908 | 0.00020219395360081816 | 0.000e+00 |
| C λ=0.00 | 2024-07-01 | 0.56526014969527705 | 0.0011305202993905541 | 0.000e+00 |
| C λ=0.25 | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| C λ=0.25 | 2024-04-01 | 0.10109697680040908 | 0.00020219395360081816 | 0.000e+00 |
| C λ=0.25 | 2024-07-01 | 0.56526014969527705 | 0.0011305202993905541 | 0.000e+00 |
| C λ=0.50 | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| C λ=0.50 | 2024-04-01 | 0.10109697680040908 | 0.00020219395360081816 | 0.000e+00 |
| C λ=0.50 | 2024-07-01 | 0.56526014969527705 | 0.0011305202993905541 | 0.000e+00 |
| C λ=0.75 | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| C λ=0.75 | 2024-04-01 | 0.10109697680040908 | 0.00020219395360081816 | 0.000e+00 |
| C λ=0.75 | 2024-07-01 | 0.098793515383219677 | 0.00019758703076643935 | 0.000e+00 |
| C λ=1.00 | 2024-01-01 | 0.99800399201596801 | 0.001996007984031936 | 0.000e+00 |
| C λ=1.00 | 2024-04-01 | 0.10109697680040913 | 0.00020219395360081827 | 0.000e+00 |
| C λ=1.00 | 2024-07-01 | 0.098793515383219621 | 0.00019758703076643925 | 0.000e+00 |
| D | 2024-01-01 | 0.99800399201596846 | 0.0019960079840319368 | 0.000e+00 |
| D | 2024-04-01 | 0.12382695422997689 | 0.00024765390845995377 | 0.000e+00 |
| D | 2024-07-01 | 0.58361667180879739 | 0.0011672333436175948 | 0.000e+00 |

Summed costs and turnover-only totals:

| Model | Σ cost (all 3 trades) | `total_turnover` in metrics (excl. initial) |
|---|---|---|
| A | 0.0021148060197007236 | 0.059399017834393719 |
| B | 0.0033287222370233082 | 0.66635712649568613 |
| C λ=0.00 / 0.25 / 0.50 | 0.0033287222370233082 | 0.66635712649568613 |
| C λ=0.75 / 1.00 | 0.0023957889683991936 | 0.19989049218362875 |
| D | 0.0034108952361094854 | 0.70744362603877431 |

**Do not use the identity `net_ann_return = gross_ann_return − total_turnover × 0.002` in the audit** — it does not hold by construction. Fees enter the daily net wealth path multiplicatively (`backtest.py`), so the annualized net-vs-gross drag is the compounded, annualized effect. Measured `net_ann_ret − gross_ann_ret`: A −0.0031770773, B −0.0049795074, C λ=0.75 −0.0036073769, D −0.0051185228; each is ≈1.50–1.51 × that model's summed cost, where `summed_cost` includes the initial entry fee that `total_turnover` excludes. The verifiable per-trade identity is the last column of the table above: `cost == turnover × 0.002`, exactly 0.000e+00 residual in all 8 models.

## 6. Self-check numbers (measured, not asserted)

1. **Weight sums = 1.** Row-sum residual `sum(w) − 1` over all 3 rebalance rows: A `0.000e+00 … 0.000e+00`; B `−1.110e-16 … 0.000e+00`; C λ=0.00 `−1.110e-16 … 0.000e+00`; C λ=0.25 `−1.110e-16 … 0.000e+00`; C λ=0.50 `−1.110e-16 … 0.000e+00`; C λ=0.75 `−1.110e-16 … 0.000e+00`; C λ=1.00 `−1.110e-16 … 0.000e+00`; D `−7.772e-16 … +4.441e-16`. Max absolute residual across all 24 weight rows = `7.772e-16` ≤ 1e-6. **No breach.**
2. **Long-only.** Smallest single weight across all 24 rows × 4 columns = `0.15644412` (D, 2024-07-01). Long-only residual `max(0, −w)` = `0.000e+00` for every entry; there are no negative weights. All rows in every model are strictly interior, so no constraint is active at w=0 in the stored targets. **No breach** (threshold 1e-9).
3. **Zero-semantic case reproduces price-only HERC.** `max|weights_B − weights_C_lambda0.0|` = `0.0` exactly on all 12 entries; files are byte-identical (equal sha256 `fd2630c4…`); `metrics_B` and `metrics_C_lambda0.0` gross and net objects are bitwise equal (`cvar95_daily` both `0.019833725359515348`). **Confirmed.**
4. **Configuration untouched.** `costs.one_way_bps = 20` in `<RUN_DIR>/experiment.yaml`; I read it, never wrote it. `metrics_D.json` records `alpha = 0.95`, `anchor_penalty = 0.5`, `semantic_lambda = 0.5`, `solver = CLARABEL`, `n_solver_fallbacks = 0`.
5. **File-identity cross-links** (relevant to any hash check): `metrics_D.json:files.weights.sha256` = `2abc4137…11a8` = actual sha256 of `weights/weights_D.csv`; `metrics_D.json:files.solutions.sha256` = `ad2f5d87…9cd17` = actual sha256 of `cvar/cvar_solutions_D.json`. Both match.

## 7. Findings the auditor must see (recorded, not smoothed)

1. **The configured semantic case is a degenerate tie with Model B.** λ ∈ {0.00, 0.25, 0.50} produce *byte-identical* weight files, identical metrics, and `comparison.json:semantic_effect_C_minus_B` = exactly 0.0 on every metric. On this synthetic dataset the semantic blend at the configured `herc_lambda = 0.5` did not change the average-linkage dendrogram, so Model C λ=0.5 is numerically Model B. The semantic effect only appears at λ ≥ 0.75, where `SIMFOOD` moves from 0.163 to 0.393 (HHI drops 0.300473 → 0.289153, ES rises 0.019834 → 0.020032, ann_ret improves -0.1671 → -0.1624). This is a real property of the data/hierarchy, not a reported pass.
2. **C λ=0.75 and λ=1.00 are near- but not bit-identical** (different byte counts 302 vs 301; turnover differs at the ~1e-16 level, e.g. `0.10109697680040908` vs `0.10109697680040913`). Identical at printed precision, distinct floats.
3. **D and its sensitivity control `weights_blend0_alpha0.95.csv` are byte-identical** (same sha256 `2abc4137…`), consistent with finding 1 — the financial anchor and the λ=0.5 semantic anchor coincide. `weights_blend0.5_alpha0.95.csv` is also that same file, so the α=0.95 solution is unique across those three sensitivity labels; α=0.90 and α=0.99 do produce different weights/hashes.
4. **Iteration counts are absent** from the solver artifact (§3); everything else requested (status, objective, duals) is present.
5. All models are evaluated on the same 140 out-of-sample days (`split.test_start = 2024-01-01` to the last returns date), so gross/net comparisons are on common dates.

## 8. Scope declaration

Executed: `model_a.py`, `herc.py`, `model_c.py`, `cvar_opt.py`, `evaluate_all.py`, plus read-only verification reads. Not executed by design: `audit_portfolio.py`, `audit_semantics.py` (auditor's), `data_quality.py`, `semantic_embed.py` (analyst's), `fetch_data.py`, `semantic_fetch.py` (no network). No upstream artifact was rewritten, re-derived or repaired; no configuration value was changed.

Handoff target for the next role: independent-auditor, with the same four `EXPERIMENT_*` values and `<RUN_DIR>` as the output directory.