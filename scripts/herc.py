"""Cluster-cut HERC with standard deviation as the risk measure (Raffinot, 2018)."""

import datetime
import os
import sys

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage, to_tree
from scipy.spatial.distance import squareform

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, load_config, log, out, sha256, write_json  # noqa: E402
from metrics import metrics_summary  # noqa: E402
from backtest import build_rebalance_dates, run_backtest, training_window  # noqa: E402


def blend_distance(d_fin, d_sem, lam):
    """Blend financial and semantic distances: D = (1-lam)*D_fin + lam*D_sem.

    lambda must lie in [0,1] (invalid values raise). lambda=0 reproduces the
    pure financial distance (Model B), lambda=1 is pure semantic.
    """
    if not 0.0 <= lam <= 1.0:
        raise ValueError(f"blend lambda must be in [0,1], got {lam}")
    d_fin = np.asarray(d_fin, dtype=float)
    d_sem = np.asarray(d_sem, dtype=float)
    if d_fin.shape != d_sem.shape:
        raise ValueError("distance matrices must have the same shape")
    return (1.0 - lam) * d_fin + lam * d_sem


def _corr_distance(returns):
    corr = (
        pd.DataFrame(np.asarray(returns, dtype=float), columns=returns.columns)
        .corr()
        .values
    )
    dist = np.sqrt(np.clip(0.5 * (1.0 - corr), 0.0, None))
    dist = 0.5 * (dist + dist.T)  # enforce exact symmetry (fp)
    np.fill_diagonal(dist, 0.0)
    return dist


def herc_weights(returns, method="average", dist_matrix=None, n_clusters=None):
    """Returns (weight vector, info dict) from hierarchical equal risk contribution.

    dist_matrix: optional precomputed distance matrix (n x n, symmetric,
    diag 0, entries in [0,1]); when None, the financial correlation distance
    sqrt(0.5*(1-rho)) is used.
    """
    n = returns.shape[1]
    if n < 2:
        raise ValueError("herc_weights: need at least 2 assets")
    r = np.asarray(returns, dtype=float)
    if not np.isfinite(r).all() or len(r) < 2:
        raise ValueError(
            "herc_weights: NaN in returns; clean the panel first (never fill silently)"
        )
    cov = pd.DataFrame(r, columns=returns.columns).cov().values
    if np.any(np.diag(cov) <= 0):
        raise ValueError("HERC needs positive volatility for every asset")
    if dist_matrix is None:
        dist = _corr_distance(returns)
    else:
        dist = np.asarray(dist_matrix, dtype=float)
        if not np.isfinite(dist).all():
            raise ValueError("Distance matrix must be finite")
        if dist.shape != (n, n):
            raise ValueError(f"dist_matrix shape {dist.shape} != ({n}, {n})")
        if np.abs(dist - dist.T).max() > 1e-9:
            raise ValueError("dist_matrix must be symmetric")
        if np.abs(np.diag(dist)).max() > 1e-9:
            raise ValueError("dist_matrix diagonal must be zero")
        if dist.min() < -1e-9 or dist.max() > 1.0 + 1e-9:
            raise ValueError("dist_matrix entries must be in [0,1]")
    condensed = squareform(dist)
    Z = linkage(condensed, method=method)  # deterministic given input order
    tree = to_tree(Z)

    k = int(np.ceil(np.sqrt(n))) if n_clusters is None else n_clusters
    if not isinstance(k, (int, np.integer)) or not 1 <= k <= n:
        raise ValueError("n_clusters must be an integer between 1 and the asset count")
    # A linkage node's id gives its merge order. Stop after the first n-k merges.
    cut = 2 * n - k
    terminal, risks, trace = {}, {}, []
    vol = np.sqrt(np.diag(cov))

    def measure(node):
        if node.id < cut or node.is_leaf():
            ids = node.pre_order()
            mix = 1 / vol[ids]
            mix /= mix.sum()
            risk = float(np.std(r[:, ids] @ mix, ddof=1))
            if risk <= 0:
                raise ValueError("Terminal cluster has zero risk")
            terminal[node.id] = (ids, mix)
        else:
            risk = measure(node.left) + measure(node.right)
        risks[node.id] = risk
        return risk

    weights = np.zeros(n)

    def allocate(node, budget):
        if node.id in terminal:
            ids, mix = terminal[node.id]
            weights[ids] = budget * mix
            return
        left, right = node.left, node.right
        share = risks[right.id] / risks[node.id]
        trace.append(
            {
                "left_ids": left.pre_order(),
                "right_ids": right.pre_order(),
                "left_risk": risks[left.id],
                "right_risk": risks[right.id],
                "left_share": share,
            }
        )
        allocate(left, budget * share)
        allocate(right, budget * (1 - share))

    measure(tree)
    allocate(tree, 1.0)
    return weights, {
        "order": tree.pre_order(),
        "linkage_method": method,
        "n_clusters": k,
        "clusters": [ids for ids, _ in terminal.values()],
        "splits": trace,
        "linkage": Z.tolist(),
    }


def semantic_matrix(record, tickers):
    if record["tickers"] != list(tickers):
        raise ValueError(
            "Semantic matrix tickers must match the ordered return columns"
        )
    return np.asarray(record["matrix"], dtype=float)


def main():
    cfg = load_config()
    returns = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    months = cfg["rebalance"]["months"]
    test_start = cfg["split"]["test_start"]
    train_years = cfg["split"]["train_window_years"]
    cost_bps = cfg["costs"]["one_way_bps"]
    ann = cfg["metrics"]["annualization"]
    rf = cfg["metrics"]["rf_annual"]
    alpha = cfg["metrics"]["cvar_alpha"]

    rebal_dates = build_rebalance_dates(returns.index, months, test_start)
    weights, meta = {}, {}
    for d in rebal_dates:
        window = training_window(returns, d, int(train_years * 252))
        w, info = herc_weights(window)
        weights[d] = w
        meta[str(d.date())] = {
            "window_start": str(window.index[0].date()),
            "window_end": str(window.index[-1].date()),
            "n_obs": int(len(window)),
            "tickers": list(window.columns),
            "financial_distance": _corr_distance(window).tolist(),
            **info,
        }

    gross, net, schedule = run_backtest(weights, returns, cost_bps=cost_bps)
    gross_metrics = metrics_summary(
        gross.values, list(weights.values()), schedule, ann=ann, rf=rf, cvar_alpha=alpha
    )
    net_metrics = metrics_summary(
        net.values, list(weights.values()), schedule, ann=ann, rf=rf, cvar_alpha=alpha
    )

    wdf = pd.DataFrame(weights, index=returns.columns).T.sort_index()
    os.makedirs(out("weights"), exist_ok=True)
    os.makedirs(out("cvar"), exist_ok=True)
    wdf.to_csv(out("weights", "weights_B.csv"))
    write_json(meta, out("cvar", "herc_meta_B.json"))
    result = {
        "model": "B_herc_financial",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rebalance_dates": [str(d.date()) for d in rebal_dates],
        "n_assets": wdf.shape[1],
        "cost_bps_one_way": cost_bps,
        "gross_metrics": gross_metrics,
        "net_metrics": net_metrics,
        "turnover_schedule": schedule.reset_index().to_dict("records"),
        "files": {
            "weights": {
                "path": "weights/weights_B.csv",
                "sha256": sha256(out("weights", "weights_B.csv")),
            },
            "meta": {
                "path": "cvar/herc_meta_B.json",
                "sha256": sha256(out("cvar", "herc_meta_B.json")),
            },
        },
    }
    write_json(result, out("metrics", "metrics_B.json"))
    log(
        "model_b",
        f"OOS {len(gross)} days; gross ES={gross_metrics[f'cvar{100 * alpha:g}_daily']:.6f} "
        f"ann_ret={gross_metrics['ann_return']:.4%}",
    )


if __name__ == "__main__":
    main()
