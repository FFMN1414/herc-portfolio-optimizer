---
name: portfolio-backtest-audit
description: Independently reconstruct a daily long-only portfolio from adjusted closes and dated target weights. Use to reconcile an agent's reported net asset values, trading costs, drawdown or expected shortfall and locate the first discrepancy in a backtest.
license: MIT
---

# Audit a portfolio backtest

**What PASS means.** The reported numbers agree with a reconstruction from the supplied inputs under the stated execution and fee assumptions. The auditor cannot establish price-calendar completeness, data authenticity, availability of signals before trading, or profitability. Removing the 50 from a 100 → 50 → 100 price path hides the drawdown. A missing rebalance cannot be inferred without an expected schedule.

Requires Python 3.9 or newer with the standard library. Runs offline.

Use the supplied weights, price snapshot, starting cash and fee assumption. An optimizer, filings or language model are unnecessary for the calculation. Run the script relative to this skill's installed directory. Write the JSON to a new output path so the source claims remain available for inspection.

```sh
python3 scripts/audit.py --prices examples/fee-rebalance/prices.csv --weights examples/fee-rebalance/weights.csv --capital 10100 --fee-bps 100 --claimed-nav examples/fee-rebalance/claimed-nav.csv
```

## Input contract

- Prices and weights are wide CSV files with a date column followed by matching asset names. A blank first column header from a pandas index is also supported. Dates are unique, ascending YYYY-MM-DD. Target dates must have prices. Missing cells, negative weights, nonpositive prices and duplicate identifiers are errors.
- Use daily adjusted closing prices in one currency. The user supplies the observation calendar and is responsible for its completeness and adjustment convention. Weights are fractional, fully invested, long-only targets at the close. Weight sums within 1e-10 of one are normalized solely for numerical roundoff.
- The initial balance is cash. Valuation starts on the first target date and ends on the last price date. Existing shares earn the return through the close before any trade. Fractional shares are allowed. The one-way fee applies per dollar bought and sold, including entry. There are no later cash flows, borrowing, fixed commissions, slippage or final liquidation. If a source uses different conventions, describe the incompatibility before comparing numbers.
- For dated reconciliation supply `--claimed-nav`, a CSV with date,net_nav in account currency covering every audited date. For summary checks supply `--claimed-metrics`, a JSON object containing any of ending_nav, total_fees, total_return, max_drawdown and daily_cvar. Drawdown is signed and starts from initial capital. Returns and CVaR are fractions. Daily CVaR averages the worst probability mass of net daily losses, including a fractional boundary day. The entry day counts. Set confidence with `--alpha` (default 0.95).
- Account-value checks allow half a cent absolute difference. Return/risk checks allow 1e-8 absolute difference. Supply unrounded fractions for risk metrics. A two-decimal currency convention is assumed for money checks.

## Interpret the output

Read the verdict and the checks actually supplied. PASS means every supplied claim matched. RECONSTRUCTED means the ledger was calculated without comparator claims. FAIL lists differences; if daily NAV was supplied, first_difference identifies the earliest divergent date. Check that day's pretrade value, amount traded, fee and net NAV against the source ledger. A difference alone does not establish the cause. INVALID describes unusable inputs. Exit codes are 0 for a match or reconstruction, 1 for a mismatch and 2 for invalid input.

The JSON includes SHA-256 hashes of input bytes and the daily ledger. A match establishes numerical consistency given the inputs. It cannot detect price survivorship bias, guarantee that target signals were available on time, or establish profitability.

Run `python3 examples/check_examples.py` to check all three packaged claims, including the deliberately omitted fee.

## Try two independent references

- **Fee example.** In the command above, starting cash of 10,100 buys 100 A shares at 100 plus 100 in fees. The next day, selling all A for 10,100 and buying 100 B at 99 costs another 200. Net NAV is 9,900. Switch the claim file to `omitted-fee-nav.csv` to model a ledger that skips this second fee. Expect exit 1 and a 200 discrepancy on 2024-01-03. Prices and claims here are constructed examples.
- **External worked result.** Run the following against the buy-and-hold example published in [vectorbt Portfolio.from_holding](https://vectorbt.dev/api/portfolio/base/#vectorbt.portfolio.base.Portfolio.from_holding). The five numeric prices and expected final account value come from the public documentation. Date labels are illustrative. This is a comparison with a published result; it does not require running vectorbt.

```sh
python3 scripts/audit.py --prices examples/vectorbt-holding/prices.csv --weights examples/vectorbt-holding/weights.csv --capital 100 --fee-bps 0 --claimed-metrics examples/vectorbt-holding/claimed-metrics.json
```
