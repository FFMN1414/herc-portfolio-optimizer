"""Hand-checkable standard-deviation HERC cases on exact covariance panels."""

import numpy as np
import pandas as pd
import pytest

import sys
import os

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"
    ),
)
from herc import herc_weights  # noqa: E402


def _panel(n_assets, corr, variances, n_obs=2000, seed=42):
    """Panel whose sample correlation equals `corr` (exact to fp) with given variances."""
    rng = np.random.default_rng(seed)
    Z = rng.normal(size=(n_obs, n_assets))
    Zc = Z - Z.mean(axis=0)
    C = Zc.T @ Zc
    L = np.linalg.cholesky(C)
    W = Zc @ np.linalg.inv(L).T  # W.T @ W == I, columns have zero mean
    Lc = np.linalg.cholesky(np.asarray(corr, dtype=float))
    X = W @ Lc.T * np.sqrt(np.asarray(variances, dtype=float))
    return pd.DataFrame(X, columns=[f"A{i}" for i in range(n_assets)])


def test_herc_two_assets_equal_variance():
    df = _panel(2, np.eye(2), [1.0, 1.0])
    w, _ = herc_weights(df)
    assert np.allclose(w, [0.5, 0.5], atol=1e-9)


def test_herc_two_assets_unequal_variance():
    df = _panel(2, np.eye(2), [4.0, 1.0])
    w, _ = herc_weights(df)
    expected = [1 / 3, 2 / 3]  # volatilities 2 and 1
    assert np.allclose(w, expected, atol=1e-9)


def test_herc_two_assets_correlated_equal_variance():
    # rho cancels in the two-asset split; result must remain 0.5/0.5
    df = _panel(2, [[1.0, 0.5], [0.5, 1.0]], [1.0, 1.0])
    w, _ = herc_weights(df)
    assert np.allclose(w, [0.5, 0.5], atol=1e-9)


def test_herc_three_assets_correlated_pair():
    rho = 0.3
    corr = [[1.0, rho, 0.0], [rho, 1.0, 0.0], [0.0, 0.0, 1.0]]
    df = _panel(3, corr, [1.0, 1.0, 1.0])
    w, _ = herc_weights(df)
    v01 = 0.5 * (1.0 + rho)
    alpha_pair = 1.0 / (np.sqrt(v01) + 1.0)  # terminal risks are volatilities
    expected = [alpha_pair / 2, alpha_pair / 2, 1.0 - alpha_pair]
    assert np.allclose(w, expected, atol=1e-9)


def test_herc_two_pairs_equal_cluster_weights():
    corr = [
        [1.0, 0.5, 0.0, 0.0],
        [0.5, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.5],
        [0.0, 0.0, 0.5, 1.0],
    ]
    df = _panel(4, corr, [2.0, 2.0, 2.0, 2.0])
    w, _ = herc_weights(df)
    assert np.allclose(w, [0.25, 0.25, 0.25, 0.25], atol=1e-9)


def test_herc_weights_sum_to_one_and_long_only():
    rng = np.random.default_rng(3)
    df = pd.DataFrame(rng.normal(0, 1, (800, 6)), columns=[f"A{i}" for i in range(6)])
    w, _ = herc_weights(df)
    assert abs(w.sum() - 1.0) < 1e-9
    assert (w >= -1e-9).all()


def test_herc_rejects_nan():
    df = _panel(3, np.eye(3), [1.0, 1.0, 1.0])
    df.iloc[0, 0] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        herc_weights(df)


def test_herc_rejects_single_asset():
    with pytest.raises(ValueError, match="at least 2"):
        herc_weights(pd.DataFrame({"A": [0.1, -0.2, 0.05]}))
