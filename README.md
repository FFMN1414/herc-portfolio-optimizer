# Auditable HERC portfolio optimizer

Compare equal weight, price-based HERC, HERC informed by business descriptions, and a CVaR optimizer anchored to the semantic portfolio. The program produces dated allocations, gross and net risk metrics, turnover, figures and independent checks. A price-only CVaR control isolates the effect of the semantic anchor.

## WorkSwarm skills · v1.2.1

Download the skill you need and import its ZIP into WorkSwarm.

- **HERC Portfolio Optimizer** builds portfolio weights and compares tail risk across strategies. Extract the matching source ZIP and point the team at the extracted project folder for the Python scripts and example data. [Skill ZIP](https://github.com/FFMN1414/herc-portfolio-optimizer/releases/download/v1.2.1/herc-cvar-portfolio-swarm.zip) · [v1.2.1 source ZIP](https://github.com/FFMN1414/herc-portfolio-optimizer/archive/refs/tags/v1.2.1.zip)
- **Portfolio Backtest Audit** independently checks a strategy’s reported results against its prices, target weights and trading fees. The ZIP includes the auditor and examples. A PASS means the reported numbers agree with the values recalculated from those inputs under the stated trading rules. [Skill ZIP](https://github.com/FFMN1414/herc-portfolio-optimizer/releases/download/v1.2.1/portfolio-backtest-audit.zip)

Both ZIPs passed backend import tests on WorkSwarm 0.2.9 and 0.2.10. The HERC example passed all 370 audit checks, and the standalone auditor flagged an omitted trading fee of 200 in the sample account. [Release notes](https://github.com/FFMN1414/herc-portfolio-optimizer/releases/tag/v1.2.1) · [Test results and reproduction steps](https://github.com/FFMN1414/herc-portfolio-optimizer/blob/v1.2.1/docs/community/release-review.md)

## Results from two historical stock portfolios

Do companies' business descriptions change the portfolio's exposure to large losses? The table shows out-of-sample daily 95% CVaR after trading costs. Each percentage is the average portfolio loss in the worst 5% of daily outcomes, with fractional weighting at the cutoff.

| Portfolio | 14 stocks, 2022–2024 | 10 stocks, 2023–2024 |
|---|---:|---:|
| A · Equal weight | 2.814% | 1.816% |
| B · Price-only HERC | 2.997% | 1.495% |
| C · HERC with business descriptions | 2.556% | 1.471% |
| Control · CVaR with the price-only anchor | 2.557% | 1.488% |
| D · CVaR with the semantic anchor | 2.197% | 1.446% |

Comparing B with C isolates the change in clustering. Comparing the control with D isolates the change of anchor under the same CVaR objective. The difference was smaller in the second universe. Both runs use fixed historical stock selections. [Main comparison](outputs/metrics/comparison.json) · [Second universe](outputs_fresh/metrics/comparison.json) · [Independent portfolio checks](outputs/verification/verification_report.json) · [WorkSwarm handoffs](runs/synthetic-bps20-20261119/handoff)

## Start

Run the following from the directory containing this README. Python 3.13 was tested.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pytest -q
```

The alternative command `pip install -r requirements.txt` includes the same pinned dependencies from `requirements.lock`.

### Run the included offline example

This four-asset example uses fictional issuers and simulated prices. Its supplied input vectors were generated from those descriptions with the same pinned encoder. After Python dependencies are installed it can run with the network disconnected. It calculates new weights, returns, figures and audit verdicts. Use a new output directory on each invocation.

```sh
.venv/bin/python scripts/run.py --config examples/synthetic/experiment.yaml --data examples/synthetic --out runs/example
```

Expect 4 strategies, 3 rebalance dates and PASS in both audit files. The raw prices and business descriptions can be regenerated using `examples/make_example.py`. In the archived four-asset case, λ = 0.5 gives the same allocations as price-only HERC. The saved λ = 0.75 case exercises a different cluster allocation. Both outcomes are valid checks of the clustering code. The synthetic price generator uses seed 4000, recorded in raw/source_notes.json. Portfolio allocation is deterministic.

### Run the real stock cases

A fresh checkout includes the synthetic inputs and the two real-stock result sets. To rebuild either real-stock case from newly downloaded prices and filings, set the environment variable `SEC_USER_AGENT` to your name and contact email. Acquisition requires internet access. The encoder downloads about 65 MB on first use.

```sh
.venv/bin/python scripts/run.py --acquire --config config/experiment.yaml --data data --out runs/main-download
.venv/bin/python scripts/run_fresh_case.py --acquire --config config/experiment_fresh.yaml --data data_fresh --out runs/fresh-download
```

With saved inputs in `data/` and `data_fresh/` and the pinned encoder cached locally, replay either case offline in a new output directory.

```sh
.venv/bin/python scripts/run.py --out runs/main
.venv/bin/python scripts/run_fresh_case.py --out runs/fresh
```

For manual WorkSwarm handoffs during live acquisition, run `fetch_data.py`, `data_quality.py`, `semantic_fetch.py` and `semantic_embed.py` in that order. Filing selection uses the rebalance dates from the validated return series. [Team workflow](skills/herc-cvar-portfolio-swarm/workflow.md)

For a custom run, copy a YAML file and set tickers, period, test start, training window, costs, blend grid, confidence and penalty. A snapshot can support a subset of its stocks and known filing-selection dates. Acquire new inputs for other dates or stocks. Existing saved results can be opened without installing Python.

## Read a run

| Path inside the result directory | Contents |
|---|---|
| `summary.json` | Completed configuration, both independent verdicts, gross and net portfolio results |
| `weights/` | Each model's target weight by close date and ticker |
| `metrics/comparison.json` | Four models, ablation differences and the financial-anchor CVaR control |
| `metrics/metrics_A.json` | Equal-weight gross/net metrics plus trading costs and turnover for each quarter |
| `metrics/sensitivity_lambda.json`, `metrics/sensitivity_alpha.json` | Sensitivity to the semantic blend and optimizer confidence |
| `cvar/`, `semantic/` | Cluster trees, distance matrices, active filings, model vectors and solver certificates |
| `verification/verification_report.json` | Portfolio, gross/net metrics and CVaR certificates, written by audit_portfolio.py |
| `verification/verification_report2.json` | Filing dates, vectors, clustering and sensitivity, written by audit_semantics.py |
| `figures/` | Cumulative wealth, risk comparisons and blend sensitivity |

The main case covers 14 stocks with a 2022–2024 test period. The second covers 10 different stocks with a 2023–2024 test period. Each holds positions between quarterly trades and charges 10 basis points per dollar traded. A daily CVaR of 0.02 means an estimated 2% average daily loss in the specified tail. `gross` is before fees and `net` includes fees. A summary appears only after both auditors pass. A failing command returns a nonzero exit code and leaves its diagnostics in the chosen directory.

The original WorkSwarm session is preserved under `runs/synthetic-bps20-20261119/`. The public copies use `<PROJECT_ROOT>` for the local filesystem path. The original 10 bps configuration used for the archived change is `runs/synthetic-bps20-20261119-base.yaml`. Handoffs 01 and 02 pass the inputs and allocations. The third role writes both files in `verification/` and records the result in `handoff/04_run_manifest.md`. This historical run predates the additional certificate checks and automatic team summary. The corresponding Python replay using the revised auditors is saved in `runs/synthetic-bps20-reviewed/`. Reproduce the revised 20 bps case using the archived experiment.yaml with the included synthetic data and a new output directory.

## Reuse and provenance

The Team Skill folder is `skills/herc-cvar-portfolio-swarm/`. Keep the repository source beside it and point the team at the project root. The role contracts specify which code to execute and which files to hand off. The Python runner is also available directly. The current verification evidence comes from executing these programs. [openJiuwen / JiuwenSwarm](https://github.com/openJiuwen-ai/jiuwenswarm)

The project began as a WorkSwarm prototype. The author revised the implementation with Codex assistance. See `docs/method.md` for the allocation, timing, cost and audit conventions, method references and limitations. Price data comes from Yahoo Finance through yfinance. Business text comes from issuer 10-Ks on SEC EDGAR. Each source retains its own terms. The downloadable product provides acquisition instructions for the raw inputs. [yfinance data-use notice](https://github.com/ranaroussi/yfinance) · [SEC EDGAR](https://www.sec.gov/search-filings)


## License and attribution

The MIT License covers the project's original source code, Team Skill definitions, and documentation. [LICENSE](LICENSE)

The Python packages retain their own licenses. The semantic encoder uses BAAI's BGE small English v1.5 model and Qdrant's quantized ONNX conversion. [BAAI model card](https://huggingface.co/BAAI/bge-small-en-v1.5) · [Qdrant conversion](https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q)

The four-asset example uses fictional issuers and simulated prices. Yahoo Finance prices and issuer filings obtained through SEC EDGAR remain subject to their respective terms. The real-stock cases include calculated outputs and instructions for acquiring source data.
