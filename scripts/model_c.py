#!/usr/bin/env python
"""Model C: semantic-enhanced HERC for the lambda grid.

For each rebalance date d:
  D_fin  = correlation distance on the rolling 3y training window (as Model B)
  D_sem  = point-in-time semantic distance (latest 10-K filing < d per ticker)
  D      = (1-lambda)*D_fin + lambda*D_sem
  weights = HERC on D (identical procedure to Model B; lambda=0 must reproduce
            Model B exactly - ablation identity)

Outputs:
  outputs/weights/weights_C_lambda{L}.csv, outputs/metrics/metrics_C_lambda{L}.json
  outputs/metrics/sensitivity_lambda.json
"""

import datetime
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, load_config, log, out, sha256, write_json  # noqa: E402
from metrics import metrics_summary  # noqa: E402
from backtest import build_rebalance_dates, run_backtest, training_window  # noqa: E402
from herc import _corr_distance, blend_distance, herc_weights, semantic_matrix  # noqa: E402


def main():
    cfg = load_config()
    returns = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    months = cfg["rebalance"]["months"]
    test_start = cfg["split"]["test_start"]
    train_years = cfg["split"]["train_window_years"]
    train_days = int(train_years * 252)
    cost_bps = cfg["costs"]["one_way_bps"]
    ann = cfg["metrics"]["annualization"]
    rf = cfg["metrics"]["rf_annual"]
    alpha = cfg["metrics"]["cvar_alpha"]
    grid = cfg["semantic"]["blend_lambda_grid"]

    sem_dists = json_load(out("semantic", "semantic_distances.json"))
    rebal_dates = build_rebalance_dates(returns.index, months, test_start)

    sensitivity = []
    for lam in grid:
        weights, structures = {}, {}
        for d in rebal_dates:
            ds = pd.Timestamp(d).date().isoformat()
            window = training_window(returns, d, train_days)
            d_fin = _corr_distance(window)
            d_sem = semantic_matrix(sem_dists[ds], returns.columns)
            d_blend = blend_distance(d_fin, d_sem, lam)
            w, info = herc_weights(window, dist_matrix=d_blend)
            weights[d] = w
            structures[ds] = dict(
                tickers=list(window.columns), distance=d_blend.tolist(), **info
            )
        gross, net, schedule = run_backtest(weights, returns, cost_bps=cost_bps)
        gm = metrics_summary(
            gross.values,
            list(weights.values()),
            schedule,
            ann=ann,
            rf=rf,
            cvar_alpha=alpha,
        )
        nm = metrics_summary(
            net.values,
            list(weights.values()),
            schedule,
            ann=ann,
            rf=rf,
            cvar_alpha=alpha,
        )
        wdf = pd.DataFrame(weights, index=returns.columns).T.sort_index()
        wdf.to_csv(out("weights", f"weights_C_lambda{lam}.csv"))
        write_json(structures, out("cvar", f"herc_meta_C_lambda{lam}.json"))
        result = {
            "turnover_schedule": schedule.reset_index().to_dict("records"),
            "model": "C_semantic_herc",
            "lambda": lam,
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "gross_metrics": gm,
            "net_metrics": nm,
            "files": {
                "weights": {
                    "path": f"weights/weights_C_lambda{lam}.csv",
                    "sha256": sha256(out("weights", f"weights_C_lambda{lam}.csv")),
                },
            },
        }
        write_json(result, out("metrics", f"metrics_C_lambda{lam}.json"))
        sensitivity.append({"lambda": lam, **{k: v for k, v in gm.items()}})
        log(
            "model_c",
            f"lambda={lam}: ES={gm[f'cvar{100 * alpha:g}_daily']:.6f} ann_ret={gm['ann_return']:.4%}",
        )

    write_json(
        {
            "sensitivity_lambda": sensitivity,
            "note": "lambda=0 must reproduce Model B (ablation identity; "
            "verified in Agent 3 audit)",
        },
        out("metrics", "sensitivity_lambda.json"),
    )
    log("model_c", "grid done")


def json_load(path):
    import json

    with open(path, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    main()
