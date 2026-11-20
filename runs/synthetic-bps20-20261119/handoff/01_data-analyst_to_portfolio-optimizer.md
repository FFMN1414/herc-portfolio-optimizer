# Handoff 01 — Data Analyst → Portfolio Optimizer

Run: `synthetic-bps20-20261119` (synthetic reuse test, offline inputs only, no network acquisition)
Role executed: Data Analyst (validate prices/filings, build daily returns, build dated semantic distance matrices)
Date of execution: 2026-11-19 (Asia/Shanghai); data_quality `generated_utc` = 2026-11-18T16:58:08.038947+00:00
Interpreter: `<PROJECT_ROOT>/.venv/bin/python` (Python 3.13.7) — no global python used.

## 0. Fixed shared paths used

- PROJECT_ROOT = `<PROJECT_ROOT>`
- RUN_DIR = `<PROJECT_ROOT>/runs/synthetic-bps20-20261119`
- EXPERIMENT_CONFIG = `<RUN_DIR>/experiment.yaml`
- EXPERIMENT_DATA_DIR = `<PROJECT_ROOT>/examples/synthetic`
- EXPERIMENT_OUT_DIR = `<RUN_DIR>`
- EXPERIMENT_PROCESSED_DIR = `<RUN_DIR>/processed`

## 1. Artifacts produced (absolute path, description, shape / row count, size, sha256)

| # | Absolute path | Description | Shape / rows | Bytes | sha256 |
|---|---|---|---|---|---|
| 1 | `<RUN_DIR>/experiment.yaml` | Run config; copy of `examples/synthetic/experiment.yaml` with only `costs.one_way_bps` changed | 73 lines / 40 leaf keys | 1536 | `afa34eeacc00277eb81b0857ae812aa55e93e11298cb1d4f1e3e0a6ce081c249` |
| 2 | `<RUN_DIR>/handoff/experiment.yaml.diff` | Unified diff proving the single edit (`diff -u` original vs run copy) | 11 lines, 1 hunk `@@ -36,7 +36,7 @@` | 288 | `1c80c7ff6929f64be82d93690d0977a8001da71e0f7aabeef00b39b8ed87aa23` |
| 3 | `<RUN_DIR>/processed/prices_aligned.csv` | Validated, date-aligned price panel (fixed universe, sorted by ticker) | **270 rows × 4 tickers** | 22924 | `1f5561e6c165627ff0be0c9f211a35037c43fc92c74848fa8c8a81571514e519` |
| 4 | `<RUN_DIR>/processed/returns.csv` | Daily simple (pct_change) asset returns, first row dropped | **269 rows × 4 tickers** | 26276 | `599ea51af16ce10e0815cd780f708b58ecb89e0d8d24922dd61b70c7ade0d8d1` |
| 5 | `<RUN_DIR>/data_quality/data_quality.json` | Data-quality / validation report with checks, file hashes, missing-data rule | 1 object, `checks` + `files` | 1265 | `d4887533e558a3493d96948d97780f44fa1c4912345f49a626698961d31e1b69` |
| 6 | `<RUN_DIR>/semantic/embeddings.json` | Frozen filing embeddings, keyed `TICKER:accession`, 384-dim, with per-filing `text_sha256`/`model_revision` | 4 filing records (4 × 384) | 44765 | `8db70eb4dc24ace927c34f31566560ab10f4ab6fca33885115270202c6959464` |
| 7 | `<RUN_DIR>/semantic/semantic_distances.json` | **Dated** business-semantic distance matrices: keys are the rebalance trade dates; each has `tickers`, `matrix` 4×4, `active_filings`, `max_filing_date`, `point_in_time_ok` | **3 dated matrices** (2024-01-01, 2024-04-01, 2024-07-01), each 4×4 | 4430 | `271b7399bf12bf3d532557311d999c6cf4542a667bcc5552c10973c608f6bf3b` |
| 8 | `<RUN_DIR>/semantic/audit.json` | Semantic audit record: model, pinned revision, counts, point-in-time flag, input/output hashes, distance formula | 1 object, 12 keys | 564 | `065df476aecbd4d676e61ceee2061ffa67915fad61b91820c5fb73b27d8a035e` |
| 9 | `<RUN_DIR>/logs/run_log.jsonl` | Evidence trail appended by `common.log` (one line per stage) | 2 lines | 247 | — |

Extra facts recorded inside artifacts: `embeddings_sha256` = `8db70eb4…95464` (= sha256 of the offline `example_vectors.json`, also the value recorded in `examples/synthetic/semantic/sources.json`); `descriptions_sha256` = `9ca7ee4e843e91bac06f9a90488926a7234807ec27aae303f72d6249d6cea5fd`; `distance` = `sqrt((1-cosine)/2)`; `words_per_chunk` = 140.

## 2. Exact commands executed (in order), with env vars used

Every invocation ran from `PROJECT_ROOT` with these four variables exported:

```
export EXPERIMENT_CONFIG=<RUN_DIR>/experiment.yaml
export EXPERIMENT_DATA_DIR=<PROJECT_ROOT>/examples/synthetic
export EXPERIMENT_OUT_DIR=<RUN_DIR>
export EXPERIMENT_PROCESSED_DIR=<RUN_DIR>/processed
```

**(1) Run directory + config copy + the single edit + proof diff**

```
mkdir -p "<RUN_DIR>/handoff"
cp examples/synthetic/experiment.yaml "<RUN_DIR>/experiment.yaml"
./.venv/bin/python -    # exact-string replacement, asserted count("  one_way_bps: 10\n") == 1, then wrote "  one_way_bps: 20\n"
diff -u examples/synthetic/experiment.yaml "<RUN_DIR>/experiment.yaml" > "<RUN_DIR>/handoff/experiment.yaml.diff"   # exit 1 = differs, as expected
```

**(2) Stage 1 — validation / returns**

```
cd "<PROJECT_ROOT>"
./.venv/bin/python scripts/data_quality.py
EXIT_DATA_QUALITY=0
```

**(3) Stage 2 — semantic distance matrices**

```
./.venv/bin/python scripts/semantic_embed.py
EXIT_SEMANTIC_EMBED=0
```

**(4) Independent verification reads** (pandas/numpy re-read of the written CSVs and JSONs; no files modified)

```
./.venv/bin/python -    # row counts, hashes, returns index monotonicity/uniqueness/finiteness, matrix symmetry/diagonal, per-ticker filing_date < trade date, text hash re-check
```

## 3. Validation counts (measured, not assumed)

**Per-script exit codes**

- `scripts/data_quality.py` → `EXIT_DATA_QUALITY=0`
- `scripts/semantic_embed.py` → `EXIT_SEMANTIC_EMBED=0`

**Tickers validated: 4 / 4 configured.** `tickers_kept = ['SIMBANK','SIMCHIP','SIMFOOD','SIMRAIL']`, `tickers_dropped = []`. Each of the 4 has a price series on every one of the 270 observed dates; sorted ticker order is identical in both CSVs and in every distance-matrix axis.

**Dates validated:**

- Price panel: **270 trading dates**, `first_date = 2023-07-03`, `last_date = 2024-07-12`, exactly the declared window (`declared_start`/`declared_end` match). `duplicate_dates = 0`, index unique, `dates_dropped_for_any_nan = 0`.
- Returns panel: **269 rows** (= 270 − 1), index `2023-07-04 … 2024-07-12`, monotonic increasing and unique; all values finite; range −0.032372 … +0.035858; `panel_shape = [269, 4]`.
- Staleness: max consecutive identical close = 0 for all four tickers; `stale_flags = {}` against `stale_threshold_days = 10`.
- Missing-data rule in force: abort on missing or nonpositive prices for the fixed universe — it did not trigger.

**Filing coverage: 4 / 4 tickers have a suitable prior filing for every rebalance date — 12 / 12 ticker-date pairs satisfied.** Each ticker has exactly one qualifying filing, `fictional-<TICKER>`, `filing_date = 2023-06-30`, strictly before all three trade dates; the selected accession, `text_sha256` re-check (recomputed from `descriptions.json`) and `point_in_time_ok = true` all match. `max_filing_date = 2023-06-30` for all three matrices.

**Semantic matrices are dated per rebalance:** 3 keys = the 3 quarterly rebalance trading dates returned by `build_rebalance_dates` (2024-01-01, 2024-04-01, 2024-07-01), matching `sources.json:valid_trade_dates` exactly (`n_rebalance_dates = 3`). Each matrix is 4×4, axis order equals `returns.csv` columns, symmetric, zero diagonal, values in 0.0000 … 0.3183.

**Offline / no model download:** the stage used the shipped `examples/synthetic/semantic/example_vectors.json`, not a fresh encode. `n_embeddings = 4`, `n_reused_vectors = 4`, so the encoder was never instantiated (`model_instance()` is only called on a cache miss) — no `snapshot_download`, no network. The attempt guard confirms it: `example_vectors.json` sha256 = `8db70eb4…95464` equals `sources.json:example_vectors_sha256`, and the written `embeddings.json` has that same hash. Model identity record: `BAAI/bge-small-en-v1.5`, revision `aa8f8b060edb00e03bfdd08813a2949946c8ba55`, dim 384.

**Failures: none.** No ticker, no date and no filing failed validation; no script raised, and no error text needs reporting. (Nothing is claimed here that was not actually executed and re-read.)

## 4. `costs.one_way_bps = 20` diff statement

The unified diff `<RUN_DIR>/handoff/experiment.yaml.diff` (`diff -u examples/synthetic/experiment.yaml <RUN_DIR>/experiment.yaml`) is a **single hunk `@@ -36,7 +36,7 @@`** containing exactly **one removed line** (`-  one_way_bps: 10`) and **one added line** (`+  one_way_bps: 20`); line counts verified as 1 and 1. An independent YAML leaf-key comparison of original vs copy reports **40 leaf keys total, 1 differing key: `costs.one_way_bps`, 10 → 20**. No other key, value, ordering or formatting changed; the copy is byte-identical to the original apart from that one line (both files are 1536 bytes).

## 5. Optimizer instructions / downstream contract

- Read returns from `<RUN_DIR>/processed/returns.csv` (269×4, index = trading date, columns in the order above).
- Read dated distance matrices from `<RUN_DIR>/semantic/semantic_distances.json`; key each rebalance date and use the stored axis order.
- Load config from `<RUN_DIR>/experiment.yaml` — `costs.one_way_bps` is **20** in this run; the lambda grid is `[0.0, 0.25, 0.5, 0.75, 1.0]` with `herc_lambda = 0.5`, `cvar_alpha = 0.95`, `split.test_start = 2024-01-01`, quarterly rebalance months `[1,4,7,10]`, `train_window_years = 0.25`.
- I do not build weights, run optimizers or run the audit checkers; those are yours / the auditor's.

## 6. Scope declaration

Executed: input validation, price alignment, daily return construction, dated semantic distance matrices, and their verification. Not executed (by design): any model/optimizer script (`model_a.py`, `model_c.py`, `herc.py`, `cvar_opt.py`, `backtest.py`, `evaluate_all.py`), any audit checker (`audit_portfolio.py`, `audit_semantics.py`), and any network acquisition (`fetch_data.py`, `semantic_fetch.py`).