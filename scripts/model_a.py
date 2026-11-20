#!/usr/bin/env python
"""Model A: equal-weight portfolio (simplest baseline).

Weights: w_i = 1/N at every rebalance date. No estimation, no look-ahead.
Outputs: outputs/weights/weights_A.csv, outputs/metrics/metrics_A.json
"""

import datetime
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, load_config, log, out, sha256, write_json  # noqa: E402
from metrics import metrics_summary  # noqa: E402
from backtest import build_rebalance_dates, run_backtest  # noqa: E402


def main():
    cfg = load_config()
    returns = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    months = cfg["rebalance"]["months"]
    test_start = cfg["split"]["test_start"]
    cost_bps = cfg["costs"]["one_way_bps"]
    ann = cfg["metrics"]["annualization"]
    rf = cfg["metrics"]["rf_annual"]
    alpha = cfg["metrics"]["cvar_alpha"]

    rebal_dates = build_rebalance_dates(returns.index, months, test_start)
    n = returns.shape[1]
    weights = {d: np.full(n, 1.0 / n) for d in rebal_dates}
    gross, net, schedule = run_backtest(weights, returns, cost_bps=cost_bps)

    gross_metrics = metrics_summary(
        gross.values, list(weights.values()), schedule, ann=ann, rf=rf, cvar_alpha=alpha
    )
    net_metrics = metrics_summary(
        net.values, list(weights.values()), schedule, ann=ann, rf=rf, cvar_alpha=alpha
    )

    wdf = pd.DataFrame(weights, index=returns.columns).T.sort_index()
    os.makedirs(out("weights"), exist_ok=True)
    os.makedirs(out("metrics"), exist_ok=True)
    wdf.to_csv(out("weights", "weights_A.csv"))
    result = {
        "model": "A_equal_weight",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rebalance_dates": [str(d.date()) for d in rebal_dates],
        "n_assets": n,
        "cost_bps_one_way": cost_bps,
        "gross_metrics": gross_metrics,
        "net_metrics": net_metrics,
        "turnover_schedule": schedule.reset_index().to_dict("records"),
        "files": {
            "weights": {
                "path": "weights/weights_A.csv",
                "sha256": sha256(out("weights", "weights_A.csv")),
            },
        },
    }
    write_json(result, out("metrics", "metrics_A.json"))
    log(
        "model_a",
        f"OOS {len(gross)} days; gross ES={gross_metrics[f'cvar{100 * alpha:g}_daily']:.6f} "
        f"ann_ret={gross_metrics['ann_return']:.4%}",
    )


if __name__ == "__main__":
    main()
