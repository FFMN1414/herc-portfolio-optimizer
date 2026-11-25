"""Black-box checks from published, hand-computed and independent optimizer outputs."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import linprog, minimize

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/portfolio-backtest-audit"
FIXTURE = SKILL / "examples/fee-rebalance"


def run(prices, weights, *args, capital=10100, bps=100):
    proc = subprocess.run(
        [sys.executable, "-I", "-S", str(SKILL / "scripts/audit.py"), "--prices", str(prices),
         "--weights", str(weights), "--capital", str(capital), "--fee-bps", str(bps), *map(str, args)],
        capture_output=True, text=True, check=False,
    )
    return proc.returncode, json.loads(proc.stdout)


def test_vectorbt_documented_example():
    data = SKILL / "examples/vectorbt-holding"
    code, report = run(data / "prices.csv", data / "weights.csv", "--claimed-metrics",
                       data / "claimed-metrics.json", capital=100, bps=0)
    assert (code, report["verdict"], report["metrics"]["ending_nav"]) == (0, "PASS", 500)


def test_rebalance_and_omitted_fee():
    def check(claim):
        return run(FIXTURE / "prices.csv", FIXTURE / "weights.csv", "--claimed-nav", FIXTURE / claim)
    code, report = check("claimed-nav.csv")
    assert (code, report["verdict"]) == (0, "PASS")
    assert report["metrics"]["total_fees"] == pytest.approx(300)
    assert report["metrics"]["max_drawdown"] == pytest.approx(9000 / 10300 - 1)
    assert report["daily_ledger"][1]["orders"] == pytest.approx({"A": -10100, "B": 9900})
    code, report = check("omitted-fee-nav.csv")
    assert (code, report["verdict"]) == (1, "FAIL")
    mismatch = report["first_difference"]
    assert mismatch["date"] == "2024-01-03"
    assert mismatch["difference"] == pytest.approx(200)


def test_reconstruction_and_fractional_tail():
    code, report = run(FIXTURE / "prices.csv", FIXTURE / "weights.csv", "--alpha", "0.625")
    # Four observations give 1.5 days in the tail. Include half the second-worst loss.
    expected = ((1 - 9000 / 10300) + 0.5 * (1 - 9900 / 10000)) / 1.5
    assert (code, report["verdict"]) == (0, "RECONSTRUCTED")
    assert report["metrics"]["daily_cvar"] == pytest.approx(expected)


@pytest.mark.parametrize("contents", [
    "date,A,A\n2024-01-02,1,0\n", "date,A,B\n2024-01-02,0.9,0\n",
    "date,A,B\n2024-01-02,1.5,-0.5\n", "date,A,B\n2024-01-01,1,0\n",
    "date,A,B\n2024-01-02,1,0\n2024-01-02,0,1\n", "date,A,B\n2024-01-02,nan,0\n",
    "date,A,B\n2024-01-02,,1\n",
])
def test_reject_bad_weights(tmp_path, contents):
    weights = tmp_path / "weights.csv"
    weights.write_text(contents)
    code, report = run(FIXTURE / "prices.csv", weights)
    assert code == 2 and report["verdict"] == "INVALID" and report["reason"]


def test_unrelated_minimum_variance_strategy(tmp_path):
    """Produce targets with SciPy SLSQP. Reprice holdings using an independent LP."""
    prices = pd.read_csv(ROOT / "examples/synthetic/raw/prices.csv", index_col=0)
    returns = prices.pct_change()
    n = len(prices.columns)
    shares = np.zeros(n)
    cash = 10000.
    # Sparse trades, including entry. Train only on returns ending before the trade.
    rebalance = {65, 100, 135, 170, 205, 240}
    rate = 0.002
    with (tmp_path / "weights.csv").open("w") as wf, (tmp_path / "nav.csv").open("w") as nf:
        ww, nw = csv.writer(wf), csv.writer(nf)
        ww.writerow(["date", *prices.columns])
        nw.writerow(["date", "net_nav"])
        for i in range(min(rebalance), len(prices)):
            day = prices.index[i]
            px = prices.iloc[i].to_numpy()
            old = shares * px
            nav = cash + old.sum()
            if i in rebalance:
                cov = returns.iloc[i-60:i].cov().to_numpy() * 252
                result = minimize(lambda w: w @ cov @ w, np.full(n, 1 / n), method="SLSQP",
                                  bounds=[(0, 1)] * n,
                                  constraints=[dict(type="eq", fun=lambda w: w.sum() - 1)])
                assert result.success
                w = result.x
                ww.writerow([day, *w])
                # Maximize attainable invested wealth, with a separate variable for
                # each absolute trade amount. Budget includes buy and sell fees.
                constraints = np.vstack((np.column_stack((w, -np.eye(n))),
                                         np.column_stack((-w, -np.eye(n))),
                                         np.r_[1., np.full(n, rate)]))
                budget = linprog(np.r_[-1., np.zeros(n)], A_ub=constraints,
                                 b_ub=np.r_[old, -old, nav], bounds=(0, None), method="highs")
                assert budget.success
                nav = budget.x[0]
                shares = nav * w / px
                cash = 0.
            nw.writerow([day, nav])
    prices.to_csv(tmp_path / "prices.csv", index_label="date")
    code, report = run(tmp_path / "prices.csv", tmp_path / "weights.csv", "--claimed-nav",
                       tmp_path / "nav.csv", capital=10000, bps=20)
    assert (code, report["verdict"], len(report["checks"])) == (0, "PASS", len(prices) - 65)
    assert max(abs(c["difference"]) for c in report["checks"]) < 1e-7


def test_claims_require_aligned_dates_and_unambiguous_fields(tmp_path):
    claim = tmp_path / "claim"
    for option, contents in [
        ("--claimed-nav", "date,net_nav\n2024-01-02,10000\n"),
        ("--claimed-metrics", '{"ending_nav":123,"ending_nav":9000}'),
        ("--claimed-metrics", '{}'),
        ("--claimed-metrics", '{"daily_cvar":true}'),
        ("--claimed-metrics", '{"unrecognized":0}'),
    ]:
        claim.write_text(contents)
        code, report = run(FIXTURE / "prices.csv", FIXTURE / "weights.csv", option, claim)
        assert (code, report["verdict"]) == (2, "INVALID")
