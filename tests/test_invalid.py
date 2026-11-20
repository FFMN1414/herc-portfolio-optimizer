"""Invalid-input / failure-handling tests (course requirement: at least one)."""
import numpy as np
import pandas as pd
import pytest

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from backtest import run_backtest  # noqa: E402
from metrics import cvar_loss, max_drawdown  # noqa: E402
from data_quality import main as quality_main  # noqa: E402


def test_backtest_rejects_wrong_weight_length():
    returns = pd.DataFrame(np.random.default_rng(1).normal(0, 0.01, (10, 3)),
                           index=pd.date_range("2022-01-03", periods=10),
                           columns=["A", "B", "C"])
    weights = {returns.index[0]: np.array([1.0, 0.0])}  # length 2 != 3
    with pytest.raises(ValueError, match="weight vector length"):
        run_backtest(weights, returns)


def test_max_drawdown_known_case():
    r = np.array([0.5, -0.5, 0.1])
    dd = max_drawdown(r)
    # path: 1 -> 1.5 -> 0.75 -> 0.825 ; max drawdown = 0.75/1.5 - 1 = -0.5
    assert dd == pytest.approx(-0.5, abs=1e-12)


def test_cvar_loss_nan_raises():
    with pytest.raises(ValueError):
        cvar_loss([np.nan, 0.01, -0.02])


@pytest.mark.parametrize("grid", [[], [0.9], [0.95, 0.95], [0, 0.95], [0.95, 1]])
def test_invalid_alpha_grid(tmp_path, grid):
    from pathlib import Path
    import yaml
    from common import load_config

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/experiment.yaml").read_text())
    data["cvar_opt"]["alpha_grid"] = grid
    config = tmp_path / "experiment.yaml"
    config.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="alpha_grid"):
        load_config(config)


def test_incomplete_lambda_audit(tmp_path, monkeypatch):
    import json
    import audit_semantics

    monkeypatch.setattr(audit_semantics, "OUT", tmp_path)
    (tmp_path / "metrics").mkdir()
    (tmp_path / "metrics/sensitivity_lambda.json").write_text(
        json.dumps({"sensitivity_lambda": [{"lambda": 0.0}]})
    )
    with pytest.raises(ValueError, match="complete configured grid"):
        audit_semantics.check_sensitivities(
            {"semantic": {"blend_lambda_grid": [0.0, 0.5]}}, lambda *args: None
        )
