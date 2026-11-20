#!/usr/bin/env python
"""Phase 2 evaluation: A/B/C/D comparison, ablation, lambda and alpha sensitivity.

Outputs:
  outputs/metrics/comparison.json        # full table + ablation deltas
  outputs/metrics/sensitivity_alpha.json # Model D across alpha in {0.90, 0.95, 0.99}
  outputs/figures/*.png                  # cumulative wealth, risk bars, sensitivity
"""

import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, load_config, log, out, write_json  # noqa: E402
from metrics import metrics_summary  # noqa: E402
from backtest import build_rebalance_dates, run_backtest, training_window  # noqa: E402
from herc import _corr_distance, blend_distance, herc_weights, semantic_matrix  # noqa: E402
from cvar_opt import cvar_problem  # noqa: E402


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def alpha_sensitivity(
    cfg,
    returns,
    sem_dists,
    rebal_dates,
    lam_sem,
    train_days,
    ann,
    rf,
    cost_bps,
    levels=None,
):
    rows = []
    for alpha in (cfg["cvar_opt"]["alpha_grid"] if levels is None else levels):
        weights, certificates = {}, []
        for d in rebal_dates:
            ds = pd.Timestamp(d).date().isoformat()
            window = training_window(returns, d, train_days)
            d_sem = semantic_matrix(sem_dists[ds], returns.columns)
            w_h, _ = herc_weights(
                window,
                dist_matrix=blend_distance(_corr_distance(window), d_sem, lam_sem),
            )
            sol = cvar_problem(
                window.values,
                w_h,
                alpha=alpha,
                penalty=cfg["cvar_opt"]["anchor_penalty"],
                solver=cfg["cvar_opt"]["solver"],
            )
            if not sol.get("is_optimal"):
                raise RuntimeError(
                    f"Sensitivity solve failed at {ds}, alpha={alpha}: {sol}"
                )
            weights[d] = sol.pop("w")
            certificates.append({"date": ds, **sol})
        gross, net, schedule = run_backtest(weights, returns, cost_bps=cost_bps)
        gm = metrics_summary(
            gross.values,
            list(weights.values()),
            schedule,
            ann=ann,
            rf=rf,
            cvar_alpha=cfg["metrics"]["cvar_alpha"],
        )
        net_metrics = metrics_summary(
            net.values, list(weights.values()), schedule, ann=ann, rf=rf,
            cvar_alpha=cfg["metrics"]["cvar_alpha"],
        )
        directory = out("cvar", "sensitivity")
        os.makedirs(directory, exist_ok=True)
        name = f"weights_blend{lam_sem:g}_alpha{alpha:g}.csv"
        pd.DataFrame.from_dict(weights, orient="index", columns=returns.columns).to_csv(
            os.path.join(directory, name)
        )
        certificate_file = f"cvar/sensitivity/solutions_blend{lam_sem:g}_alpha{alpha:g}.json"
        write_json({"solutions": certificates}, out(certificate_file))
        rows.append(
            {
                "alpha": alpha,
                "evaluation_alpha": cfg["metrics"]["cvar_alpha"],
                "weights_file": "cvar/sensitivity/" + name,
                "certificate_file": certificate_file,
                "net": net_metrics,
                **gm,
            }
        )
    return rows


def main():
    cfg = load_config()
    returns = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    months = cfg["rebalance"]["months"]
    test_start = cfg["split"]["test_start"]
    train_days = int(cfg["split"]["train_window_years"] * 252)
    ann = cfg["metrics"]["annualization"]
    rf = cfg["metrics"]["rf_annual"]
    cost_bps = cfg["costs"]["one_way_bps"]
    lam_main = cfg["semantic"]["herc_lambda"]
    rebal_dates = build_rebalance_dates(returns.index, months, test_start)
    cname = f"C_semantic_lambda{lam_main}"
    risk_key = f"cvar{100 * cfg['metrics']['cvar_alpha']:g}_daily"

    models = {
        "A_equal_weight": load_json(out("metrics", "metrics_A.json")),
        "B_herc_financial": load_json(out("metrics", "metrics_B.json")),
        f"C_semantic_lambda{lam_main}": load_json(
            out("metrics", f"metrics_C_lambda{lam_main}.json")
        ),
        "D_semantic_cvar": load_json(out("metrics", "metrics_D.json")),
    }
    sens = load_json(out("metrics", "sensitivity_lambda.json"))["sensitivity_lambda"]

    comparison = {}
    for name, m in models.items():
        comparison[name] = {"gross": m["gross_metrics"], "net": m["net_metrics"]}
    g = {k: v["gross"] for k, v in comparison.items()}
    ablation = {
        "semantic_effect_C_minus_B": {
            k: g[cname][k] - g["B_herc_financial"][k]
            for k in g["B_herc_financial"]
            if k != "n_days"
        },
        "cvar_effect_D_minus_C": {
            k: g["D_semantic_cvar"][k] - g[cname][k] for k in g[cname] if k != "n_days"
        },
        "note": "lower CVaR/vol and less negative drawdown indicate lower risk; "
        "lambda=0 in sensitivity_lambda equals Model B by construction",
    }
    sens_alpha = alpha_sensitivity(
        cfg,
        returns,
        load_json(out("semantic", "semantic_distances.json")),
        rebal_dates,
        lam_main,
        train_days,
        ann,
        rf,
        cost_bps,
    )

    control = alpha_sensitivity(
        cfg,
        returns,
        load_json(out("semantic", "semantic_distances.json")),
        rebal_dates,
        0.0,
        train_days,
        ann,
        rf,
        cost_bps,
        levels=[cfg["metrics"]["cvar_alpha"]],
    )[0]
    control_net = control.pop("net")
    write_json(
        {
            "financial_anchor_cvar_control_net": control_net,
            "comparison": comparison,
            "ablation": ablation,
            "financial_anchor_cvar_control_gross": control,
        },
        out("metrics", "comparison.json"),
    )
    write_json(
        {"sensitivity_alpha_modelD": sens_alpha},
        out("metrics", "sensitivity_alpha.json"),
    )

    # ---------------- figures ----------------
    os.makedirs(out("figures"), exist_ok=True)
    wealth = {}
    wmap = {
        "A_equal_weight": "weights_A.csv",
        "B_herc_financial": "weights_B.csv",
        cname: f"weights_C_lambda{lam_main}.csv",
        "D_semantic_cvar": "weights_D.csv",
    }
    for name, m in models.items():
        path = out("weights", wmap[name])
        wdf = pd.read_csv(path, index_col=0, parse_dates=True)
        holdings = {d: row.to_numpy() for d, row in wdf.iterrows()}
        gross, _, _ = run_backtest(holdings, returns, cost_bps)
        wealth[name] = (1 + gross).cumprod()
    pd.DataFrame(wealth).to_csv(out("metrics", "gross_wealth.csv"))

    plt.figure(figsize=(9, 5))
    for name, w in wealth.items():
        label = {
            "A_equal_weight": "A equal-weight",
            "B_herc_financial": "B HERC",
            cname: f"C semantic HERC (λ={lam_main:g})",
            "D_semantic_cvar": "D semantic HERC + CVaR",
        }[name]
        plt.plot(w.index, w, label=label)
    plt.title(
        f"Out-of-sample cumulative wealth (gross, {wealth[name].index[0].year}–{wealth[name].index[-1].year})"
    )
    plt.ylabel("wealth (1 = initial)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out("figures", "cumulative_wealth.png"), dpi=130)

    labels = list(comparison.keys())
    short = ["A", "B", f"C(λ={lam_main:g})", "D"]
    cvar = [comparison[k]["gross"][risk_key] for k in labels]
    vol = [comparison[k]["gross"]["ann_vol"] for k in labels]
    x = np.arange(len(labels))
    plt.figure(figsize=(8, 4.5))
    plt.bar(x - 0.2, cvar, 0.4, label=risk_key, color="#c0392b")
    plt.bar(x + 0.2, vol, 0.4, label="ann. vol", color="#2980b9")
    plt.xticks(x, short)
    plt.title("Tail risk and volatility by model (gross)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out("figures", "risk_bars.png"), dpi=130)

    lams = [r["lambda"] for r in sens]
    cv = [r[risk_key] for r in sens]
    ar = [r["ann_return"] for r in sens]
    plt.figure(figsize=(8, 4.5))
    plt.plot(lams, cv, "o-", label=risk_key, color="#c0392b")
    plt.plot(lams, ar, "s--", label="ann. return", color="#27ae60")
    plt.axvline(lam_main, color="gray", ls=":", label=f"main λ={lam_main:g}")
    plt.xlabel("semantic blending λ")
    plt.title("Sensitivity to semantic blending (Model C)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out("figures", "lambda_sensitivity.png"), dpi=130)

    log("evaluate", "comparison + ablation + sensitivities + figures written")


if __name__ == "__main__":
    main()
