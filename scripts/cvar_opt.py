#!/usr/bin/env python
"""Model D: CVaR optimization anchored to the SEMANTIC-ENHANCED HERC allocation.

Convex formulation (alpha = 0.95, long-only, fully invested):

    min_{w, eta, z}   eta + (1 / ((1-alpha) * T)) * sum_t z_t
                      + (lambda_pen / 2) * || w - w_HERC_semantic ||_2^2
    s.t.   z_t >= - r_t' w - eta,   z_t >= 0
           w >= 0,   1' w = 1

The anchor is the Model-C HERC allocation at the config's semantic lambda
(default 0.5): distance D = (1-lam)*D_fin + lam*D_sem, point-in-time semantic
matrix. The HERC allocation is an ANCHOR (quadratic proximity penalty), not
claimed to be the optimum of this problem. Solver status and objective are
retained; on solver failure the anchor is returned with a 'fallback' flag.

Outputs: outputs/weights/weights_D.csv, outputs/metrics/metrics_D.json,
         outputs/cvar/cvar_solutions_D.json
"""

import datetime
import json
import os
import sys

import cvxpy as cp
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, load_config, log, out, sha256, write_json  # noqa: E402
from metrics import metrics_summary  # noqa: E402
from backtest import build_rebalance_dates, run_backtest, training_window  # noqa: E402
from herc import _corr_distance, blend_distance, herc_weights, semantic_matrix  # noqa: E402


def cvar_problem(R, w_anchor, alpha=0.95, penalty=0.5, solver="CLARABEL"):
    """Solve the anchored CVaR problem. Returns dict with w, status, objective, LP CVaR."""
    if not 0 < alpha < 1 or penalty < 0 or not np.isfinite(R).all():
        raise ValueError("Invalid CVaR probability, penalty or scenario matrix")
    T, n = R.shape
    w = cp.Variable(n)
    eta = cp.Variable()
    z = cp.Variable(T)
    lam = 1.0 / ((1.0 - alpha) * T)
    objective = cp.Minimize(
        eta + lam * cp.sum(z) + (penalty / 2.0) * cp.sum_squares(w - w_anchor)
    )
    constraints = [z >= -R @ w - eta, z >= 0, w >= 0, cp.sum(w) == 1]
    prob = cp.Problem(objective, constraints)
    try:
        prob.solve(solver=solver)
    except cp.error.SolverError as e:  # noqa: BLE001
        return {"solver_error": repr(e)}
    w_val = np.asarray(w.value, dtype=float) if w.value is not None else None
    cvar_lp = None
    if w_val is not None and eta.value is not None and z.value is not None:
        cvar_lp = float(eta.value + lam * np.sum(z.value))
    return {
        "w": w_val,
        "status": str(prob.status),
        "objective": float(prob.value) if prob.value is not None else None,
        "cvar_lp": cvar_lp,
        "eta": float(eta.value) if eta.value is not None else None,
        "dual_tail": constraints[0].dual_value.tolist() if constraints[0].dual_value is not None else None,
        "dual_long": constraints[2].dual_value.tolist() if constraints[2].dual_value is not None else None,
        "dual_budget": float(constraints[3].dual_value) if constraints[3].dual_value is not None else None,
        "alpha": alpha,
        "penalty": penalty,
        "solver": solver,
        "iterations": getattr(prob.solver_stats, "num_iters", None),
        "is_optimal": str(prob.status) in ("optimal", "optimal_inaccurate")
        and cvar_lp is not None and all(c.dual_value is not None for c in constraints),
    }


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
    solver = cfg["cvar_opt"]["solver"]
    penalty = cfg["cvar_opt"]["anchor_penalty"]
    lam_sem = cfg["semantic"]["herc_lambda"]

    with open(out("semantic", "semantic_distances.json"), encoding="utf-8") as f:
        sem_dists = json.load(f)

    rebal_dates = build_rebalance_dates(returns.index, months, test_start)
    weights, solutions = {}, []
    for d in rebal_dates:
        ds = pd.Timestamp(d).date().isoformat()
        window = training_window(returns, d, train_days)
        d_fin = _corr_distance(window)
        d_sem = semantic_matrix(sem_dists[ds], returns.columns)
        w_h, _ = herc_weights(window, dist_matrix=blend_distance(d_fin, d_sem, lam_sem))
        R = window.values
        sol = cvar_problem(R, w_h, alpha=alpha, penalty=penalty, solver=solver)
        if sol.get("w") is None or not sol.get("is_optimal", False):
            log(
                "model_d",
                f"{d.date()}: solver {sol.get('status', sol.get('solver_error'))} -> fallback HERC",
            )
            sol["fallback_used"] = True
            sol["w"] = w_h
        weights[d] = sol["w"]
        sol.pop("w", None)
        solutions.append({"date": str(d.date()), **sol})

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
    wdf.to_csv(out("weights", "weights_D.csv"))
    write_json({"solutions": solutions}, out("cvar", "cvar_solutions_D.json"))
    result = {
        "model": "D_semantic_herc_cvar",
        "turnover_schedule": schedule.reset_index().to_dict("records"),
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "formulation": "min eta + (1/((1-alpha)T)) sum z + (pen/2)||w - w_HERC_sem||^2 "
        "s.t. z >= -Rw - eta, z >= 0, w >= 0, sum w = 1",
        "anchor": f"semantic HERC at lambda={lam_sem} (D = (1-lam)*D_fin + lam*D_sem)",
        "solver": solver,
        "alpha": alpha,
        "anchor_penalty": penalty,
        "semantic_lambda": lam_sem,
        "n_solver_fallbacks": sum(1 for s in solutions if s.get("fallback_used")),
        "rebalance_dates": [str(d.date()) for d in rebal_dates],
        "gross_metrics": gross_metrics,
        "net_metrics": net_metrics,
        "files": {
            "weights": {
                "path": "weights/weights_D.csv",
                "sha256": sha256(out("weights", "weights_D.csv")),
            },
            "solutions": {
                "path": "cvar/cvar_solutions_D.json",
                "sha256": sha256(out("cvar", "cvar_solutions_D.json")),
            },
        },
    }
    write_json(result, out("metrics", "metrics_D.json"))
    log(
        "model_d",
        f"OOS {len(gross)} days; gross ES={gross_metrics[f'cvar{100 * alpha:g}_daily']:.6f} "
        f"ann_ret={gross_metrics['ann_return']:.4%}; fallbacks={result['n_solver_fallbacks']}",
    )


if __name__ == "__main__":
    main()
