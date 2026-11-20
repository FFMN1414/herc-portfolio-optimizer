"""Regression cases for execution order, trade funding and filing provenance."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backtest import run_backtest, training_window
from herc import semantic_matrix
from metrics import cvar_loss, max_drawdown
from semantic_fetch import extract_item1, latest


def test_new_target_cannot_earn_execution_day_return():
    dates = pd.date_range("2024-01-01", periods=4)
    returns = pd.DataFrame(
        [[1.0, 0.0], [0.0, 0.2], [1.0, 0.0], [0.0, 0.3]], index=dates
    )
    weights = {dates[0]: [1.0, 0.0], dates[2]: [0.0, 1.0]}
    gross, _, schedule = run_backtest(weights, returns)
    np.testing.assert_allclose(gross, [0, 0, 1, 0.3])
    assert schedule.turnover.iloc[-1] == pytest.approx(2)
    assert training_window(returns, dates[2], 2).index[-1] == dates[1]
    with pytest.raises(ValueError, match="completed training"):
        training_window(returns, dates[1], 2)


def test_equal_weight_drift_and_cost_funding():
    idx = pd.date_range("2024-01-01", periods=3)
    returns = pd.DataFrame([[0.0, 0.0], [1.0, 0.0], [0.0, 0.0]], index=idx)
    targets = {idx[0]: [0.5, 0.5], idx[2]: [0.5, 0.5]}
    _, net, trades = run_backtest(targets, returns, 10)
    # Before trade two, the assets are 2/3 and 1/3. Total traded is 1/3.
    assert trades.turnover.iloc[1] == pytest.approx(1 / 3)
    assert net.iloc[0] == pytest.approx(1 / 1.001 - 1)
    assert net.iloc[2] == pytest.approx(-0.001 / 3)


def test_fractional_tail_and_initial_loss():
    assert cvar_loss([-0.09, -0.03, 0.02, 0.1], 0.625) == pytest.approx(
        (0.09 + 0.5 * 0.03) / 1.5
    )
    assert max_drawdown([-0.2, 0.1]) == pytest.approx(-0.2)


def test_business_section_skips_contents_and_cross_references():
    prose = (
        "Our company provides banking and lending services to customers across multiple operating segments. "
        * 28
    )
    raw = (
        "<html>Item 1. Business 3 Overview 4 Item 1A. Risk Factors 5 "
        "Item 1 of Part I contains a reference to executive officers. "
        "<p>Item 1. B<span>USINESS</span></p><p>"
        + prose + " See Item 1A. Risk Factors for additional details. Our retail segment expanded."
        + "</p>Item 1A. Risk Factors</html>"
    )
    body, _ = extract_item1(raw.encode())
    assert body.rstrip(".").endswith("Our retail segment expanded")
    assert body.startswith("Our company provides banking")
    with pytest.raises(ValueError, match="substantive"):
        extract_item1(b"<html>Item 1. Business 1 Item 1A. Risk Factors 2</html>")


def test_same_day_filing_unavailable_and_ordered_tickers_required():
    entries = [
        {"accession": "old", "filing_date": "2021-07-30"},
        {"accession": "new", "filing_date": "2022-01-03"},
    ]
    assert latest(entries, "2022-01-03")["accession"] == "old"
    with pytest.raises(ValueError, match="No 10-K"):
        latest(entries, "2021-07-01")
    with pytest.raises(ValueError, match="ordered"):
        semantic_matrix({"tickers": ["B", "A"], "matrix": [[0, 1], [1, 0]]}, ["A", "B"])


@pytest.mark.parametrize("closes, expected", [([1, 2, 3], 1), ([1, 1, 2, 2, 2], 3), ([5] * 10, 10)])
def test_identical_closes_count_trading_days(closes, expected):
    from data_quality import longest_flat_run

    assert longest_flat_run(pd.Series(closes)) == expected


@pytest.mark.parametrize("reference", [
    'Please review "Item 1A. Risk Factors" of this Form 10-K.',
    "See 'Item 1A. Risk Factors' for details.",
    "See ‘Item 1A. Risk Factors’ for details.",
    "See Part I, Item 1A. Risk Factors for additional information.",
])
def test_true_item_heading_after_part_i(reference):
    text = ("Our customers use the products of this business. " * 30 + reference
            + " Sales increased. Executive officer details are included in Part I.")
    raw = ("<p>Item 1. Business</p><p>" + text + "</p><h2>Item 1A. Risk Factors</h2>"
           "<p>Excluded risk narrative.</p><h2>Item 2. Properties</h2>")
    body, _ = extract_item1(raw.encode())
    assert body.rstrip(".") == text.rstrip(".")


def test_example_generator_does_not_recertify_stale_vectors(tmp_path, monkeypatch):
    import importlib.util
    import json
    import shutil

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("make_example", root / "examples/make_example.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    demo = tmp_path / "synthetic"
    shutil.copytree(root / "examples/synthetic", demo)
    monkeypatch.setattr(generator, "BASE", demo)
    generator.main()
    manifest = demo / "semantic/sources.json"
    assert "example_vectors_sha256" in json.loads(manifest.read_text())
    business = generator.BUSINESSES["SIMBANK"]
    monkeypatch.setitem(generator.BUSINESSES, "SIMBANK", ("changed banking business", *business[1:]))
    generator.main()
    assert "example_vectors_sha256" not in json.loads(manifest.read_text())
    assert (demo / "semantic/example_vectors.json").exists()
