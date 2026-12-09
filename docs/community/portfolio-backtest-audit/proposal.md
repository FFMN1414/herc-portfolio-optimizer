# Proposal for the openJiuwen Swarm Skills Hub

**Title** · Portfolio Backtest Audit  
**Asset** · Regular Skill, MIT, Python standard library, offline  
**Audience** · Finance-agent developers who have produced portfolio weights and want a second calculation before reporting performance.

## Proposed listing

**What PASS means.** The reported numbers agree with a reconstruction from the supplied inputs under the stated execution and fee assumptions. The auditor cannot establish price-calendar completeness, data authenticity, availability of signals before trading, or profitability. Removing the 50 from a 100 → 50 → 100 price path hides the drawdown. A missing rebalance cannot be inferred without an expected schedule.

Give the Skill adjusted closing prices, dated target weights, starting cash, a fee rate and a reported daily account value or summary metric. It independently rebuilds holdings and cash. It identifies the first date a reported account value differs, shows the trades and fee at that close, and returns a machine-readable verdict. Without reported values, it explicitly labels the output as a reconstruction.

A maintainer can try this without a model key or a finance package. In the worked example the source portfolio switches entirely from A to B. The correct closing value is 9,900. A deliberately faulty ledger reports 10,100. The auditor identifies the 200 difference on the switch date, even though the claimed values agreed the previous day.

## Review in two minutes

Open the [self-contained Skill](../../../skills/portfolio-backtest-audit/SKILL.md) and run these commands from its directory. Each command writes JSON to stdout.

```sh
python3 scripts/audit.py --prices examples/fee-rebalance/prices.csv --weights examples/fee-rebalance/weights.csv --capital 10100 --fee-bps 100 --claimed-nav examples/fee-rebalance/claimed-nav.csv
python3 scripts/audit.py --prices examples/fee-rebalance/prices.csv --weights examples/fee-rebalance/weights.csv --capital 10100 --fee-bps 100 --claimed-nav examples/fee-rebalance/omitted-fee-nav.csv
```

Expected outcomes are PASS with exit 0 and FAIL with exit 1. In the second report inspect first_difference and the matching daily_ledger row. The signed orders are a sale of 10,100 and a purchase of 9,900. The 1% one-way charge on each gives a total fee of 200. The fee rate is deliberately large for ease of hand calculation.

## Evidence and scope

| Evidence | What it checks |
| --- | --- |
| Packaged Skill extracted and run with Python isolated mode and site packages disabled | Offline standalone execution on the two fee fixtures and the external reference |
| Published vectorbt holding example, five price observations, capital 100 | Ending value matches the documented 500. This is a worked reference comparison; it does not exercise a vectorbt installation. |
| New SciPy minimum-variance producer with six rebalances on synthetic prices | A linear program independently solves post-fee investable wealth. Every one of the 205 daily values agrees with the Skill within 1e-7 currency units. The producer and reference are included in the repository test. |
| Two historical stock universes, five saved strategies per universe | Reconstruction from cached adjusted prices and dated targets agrees with each saved net maximum drawdown and daily 95% CVaR. Twenty claims compared; largest absolute difference below 5e-16. |
| Invalid data and partial-tail test | Duplicate tickers, dates, missing values, negative weights and incomplete budgets produce INVALID; fractional tail mass is exercised. |

[Recorded output](evidence.json) · [Executable tests](../../../tests/test_portable_audit.py) · [External reference](https://vectorbt.dev/api/portfolio/base/#vectorbt.portfolio.base.Portfolio.from_holding)

## Fit with existing work

Open-source backtesting and bias-review skills cover strategy simulation and the assumptions that can invalidate a study. This proposed Skill gives an agent a narrower operation after another strategy has emitted weights: reconstruct the reported daily account path under a documented close-execution convention and identify the first numerical disagreement. Existing finance agents can call it without adopting the HERC strategy. A discrepancy calls for reviewing the source ledger and execution assumptions; it does not by itself prove an engine bug.

[Existing backtesting and bias review Skill](https://github.com/quantskills/skill-backtesting-bias-avoidance) · [JiuwenSwarm](https://github.com/openJiuwen-ai/jiuwenswarm)

## Suggested WorkSwarm review prompt

> Use portfolio-backtest-audit to check the fee-rebalance example at 100 basis points with initial cash 10,100. Audit both supplied NAV files separately. Report the first divergent date, the signed dollar orders, the fee and the account-value difference, citing the fields in the generated ledger. Tell me which reported claims you actually checked.

Scope for this version is fully invested, long-only, fractional-share portfolios, a single currency and proportional trading fees. The evidence here covers the installed WorkSwarm regular-Skill validator and packager, plus direct execution of the packaged Python program. A fresh WorkSwarm chat selecting and invoking the new regular Skill is a separate acceptance check. The historical three-role HERC run relates to the original Team Skill.

## Submission assets

The Hub listing can use the proposed title and description above, the Skill folder containing SKILL.md, and the accompanying [PNG icon](icon.png). The reviewer can also use the official local WorkSwarm packager to create a .skill archive of that folder.
