"""Independent raw-price share ledger, performance measures and solver certificate checks."""

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from audit_io import DATA, OUT, PROCESSED, audit, load


def reference_ledger(prices, targets, rate):
    shares = np.zeros(prices.shape[1])
    cash = previous = 1.0
    rows, trades = [], []
    for day, row in prices.loc[targets.index[0] :].iterrows():
        price = row.to_numpy()
        before = shares @ price + cash
        after = before
        if day in targets.index:
            target = targets.loc[day].to_numpy()
            old = shares * price

            def balance(nav):
                return nav + rate * np.abs(nav * target - old).sum() - before

            after = brentq(balance, 0.0, before) if rate else before
            trades.append(np.abs(after * target - old).sum() / before)
            shares = after * target / price
            cash = 0.0
        rows.append((before / previous - 1, after / previous - 1))
        previous = after
    return np.array(rows).T, np.array(trades)


def expected_shortfall(r, alpha):
    loss = -np.asarray(r)
    cutoff = np.quantile(loss, alpha, method="inverted_cdf")
    return float(cutoff + np.maximum(loss - cutoff, 0).mean() / (1 - alpha))


def reference_metrics(r, targets, turnover, cfg):
    ann, rf, alpha = (
        cfg["metrics"][k] for k in ("annualization", "rf_annual", "cvar_alpha")
    )
    nav = pd.Series(np.r_[1.0, (1 + r).cumprod()])
    vol = np.std(r, ddof=1) * np.sqrt(ann)
    return {
        f"cvar{100 * alpha:g}_daily": expected_shortfall(r, alpha),
        "n_days": len(r),
        "ann_vol": vol,
        "max_drawdown": (nav / nav.cummax() - 1).min(),
        "ann_return": nav.iloc[-1] ** (ann / len(r)) - 1,
        "sharpe": (r.mean() - ((1 + rf) ** (1 / ann) - 1)) * ann / vol if vol else None,
        "total_turnover": turnover[1:].sum(),
        "avg_hhi": targets.pow(2).sum(axis=1).mean(),
    }


def check(cfg, record):
    assets = sorted(cfg["universe"]["tickers"])
    px = (
        pd.read_csv(DATA / "raw/prices.csv", index_col=0, parse_dates=True)
        .sort_index()
        .loc[cfg["data"]["start"] : cfg["data"]["end"], assets]
    )
    ret = px.div(px.shift()).iloc[1:] - 1
    saved = pd.read_csv(PROCESSED / "returns.csv", index_col=0, parse_dates=True)
    if not saved.index.equals(ret.index) or list(saved) != assets:
        raise ValueError("Processed return axes disagree with raw data")
    record(
        "raw_to_processed_returns",
        np.max(np.abs(saved.to_numpy() - ret.to_numpy())),
        1e-12,
    )
    valid = ret.loc[cfg["split"]["test_start"] :].index
    dates = valid[valid.month.isin(cfg["rebalance"]["months"])]
    dates = dates.to_series().groupby(dates.to_period("M")).first().tolist()
    result = load(OUT / "metrics/comparison.json")
    table = result["comparison"]
    blend = float(cfg["semantic"]["herc_lambda"])
    mapping = {
        "A": "A_equal_weight",
        "B": "B_herc_financial",
        "D": "D_semantic_cvar",
        f"C_lambda{blend}": f"C_semantic_lambda{blend}",
    }
    rate = cfg["costs"]["one_way_bps"] / 10000
    saved_wealth = pd.read_csv(
        OUT / "metrics/gross_wealth.csv", index_col=0, parse_dates=True
    )
    all_weights = {}
    for model in ["A", "B", "D"] + [
        f"C_lambda{float(x)}" for x in cfg["semantic"]["blend_lambda_grid"]
    ]:
        w = pd.read_csv(
            OUT / "weights" / f"weights_{model}.csv", index_col=0, parse_dates=True
        )
        if (
            list(w) != assets
            or w.index.tolist() != dates
            or not np.isfinite(w).all().all()
        ):
            raise ValueError(f"{model} target tickers, dates or values invalid")
        record(
            model + "_fully_invested",
            np.abs(w.sum(axis=1) - 1).max(),
            cfg["verification"]["tol_sum_weights"],
        )
        record(
            model + "_long_only",
            max(0.0, -w.min().min()),
            cfg["verification"]["tol_long_only"],
        )
        if model == "A":
            record(
                "equal_weight_target",
                np.max(np.abs(w.to_numpy() - 1 / len(assets))),
                1e-12,
            )
        all_weights[model] = w
        paths, trades = reference_ledger(px, w, rate)
        metrics = load(OUT / "metrics" / f"metrics_{model}.json")
        schedule = metrics["turnover_schedule"]
        if [pd.Timestamp(e["date"]) for e in schedule] != dates:
            raise ValueError("Trade schedule dates differ")
        for field, ref in (("turnover", trades), ("cost", rate * trades)):
            record(
                model + "_" + field,
                np.max(np.abs(ref - [e[field] for e in schedule])),
                1e-8,
            )
        for mode, r in zip(("gross", "net"), paths, strict=True):
            expected = reference_metrics(r, w, trades, cfg)
            actual = metrics[mode + "_metrics"]
            for key, val in expected.items():
                if val is None:
                    if actual[key] is not None:
                        raise ValueError(f"{model} {key} should be undefined")
                    continue
                diff = abs(actual[key] - val)
                if model in mapping:
                    diff = max(diff, abs(table[mapping[model]][mode][key] - val))
                record(f"{model}_{mode}_{key}", diff, 1e-8)
        if model in mapping:
            if not saved_wealth.index.equals(px.loc[dates[0] :].index):
                raise ValueError("Saved wealth dates differ from reference")
            record(
                model + "_wealth_curve",
                np.abs((1 + paths[0]).cumprod() - saved_wealth[mapping[model]]).max(),
                1e-8,
            )
    cname = mapping[f"C_lambda{blend}"]
    pairs = (("semantic_effect_C_minus_B", cname, mapping["B"]),
             ("cvar_effect_D_minus_C", mapping["D"], cname))
    for label, left, right in pairs:
        diff = result["ablation"][label]
        for k, value in table[left]["gross"].items():
            if k != "n_days":
                record(f"{label}_{k}", abs(value - table[right]["gross"][k] - diff[k]), 1e-10)
    sensitivity = load(OUT / "metrics/sensitivity_alpha.json")[
        "sensitivity_alpha_modelD"
    ]
    control = result["financial_anchor_cvar_control_gross"]
    if control["alpha"] != cfg["metrics"]["cvar_alpha"]:
        raise ValueError("Financial control confidence differs from main model")
    cases = [(row, f"C_lambda{blend}", row["net"]) for row in sensitivity]
    cases.append((control, "B", result["financial_anchor_cvar_control_net"]))
    for row, anchor_model, net_metrics in cases:
        for field in ("weights_file", "certificate_file"):
            if not (OUT / row[field]).resolve().is_relative_to((OUT / "cvar").resolve()):
                raise ValueError(f"{field} must point into the manifested cvar directory")
        targets = pd.read_csv(OUT / row["weights_file"], index_col=0, parse_dates=True)
        if targets.index.tolist() != dates or list(targets) != assets:
            raise ValueError("Sensitivity target axes mismatch")
        paths, trades = reference_ledger(px, targets, rate)
        reference = reference_metrics(paths[0], targets, trades, cfg)
        record(
            row["weights_file"],
            max(abs(row[k] - v) for k, v in reference.items() if v is not None),
            1e-8,
        )
        net_ref = reference_metrics(paths[1], targets, trades, cfg)
        record(row["weights_file"] + "_net",
               max(abs(net_metrics[k] - v) for k, v in net_ref.items() if v is not None), 1e-8)
        verify_solutions(cfg, record, row["certificate_file"], targets, all_weights[anchor_model],
                         ret, row["alpha"], row["weights_file"])
    verify_solutions(cfg, record, "cvar/cvar_solutions_D.json", all_weights["D"],
                     all_weights[f"C_lambda{blend}"], ret, cfg["metrics"]["cvar_alpha"], "D")


def verify_solutions(cfg, record, filename, targets, anchors, ret, alpha, label):
    sols = load(OUT / filename)["solutions"]
    dates = targets.index.tolist()
    if [pd.Timestamp(s["date"]) for s in sols] != dates:
        raise ValueError("Solver date mismatch")
    for day, sol in zip(dates, sols, strict=True):
        key = f"{label}_{day.date()}"
        if sol.get("fallback_used") or sol["status"] not in (
            "optimal",
            "optimal_inaccurate",
        ):
            raise ValueError(
                f"{key}: solver status {sol.get('status')}, fallback={sol.get('fallback_used')}"
            )
        scenario = (
            ret[ret.index < day]
            .tail(int(cfg["split"]["train_window_years"] * 252))
            .to_numpy()
        )
        w = targets.loc[day].to_numpy()
        anchor = anchors.loc[day].to_numpy()
        pen = cfg["cvar_opt"]["anchor_penalty"]
        if sol["alpha"] != alpha or sol["penalty"] != pen:
            raise ValueError(f"{key}: wrong solver parameters")
        tol = cfg["verification"]
        record(key + "_primal", max(abs(w.sum()-1), max(0.0, -min(w))), tol["tol_primal_feasibility"])
        eta = sol["eta"]
        u, v, b = (
            np.array(sol["dual_tail"]),
            np.array(sol["dual_long"]),
            sol["dual_budget"],
        )
        cap = 1 / ((1 - alpha) * len(scenario))
        loss = -scenario @ w
        z = np.maximum(loss - eta, 0.0)
        exact = expected_shortfall(-loss, alpha)
        obj = exact + pen * np.sum((w - anchor) ** 2) / 2
        g = -scenario.T @ u - v + b
        dual = g @ anchor - g @ g / (2 * pen) - b
        record(key + "_objective", abs(obj - sol["objective"]), 1e-8)
        record(key + "_scenario_ES", abs(exact - sol["cvar_lp"]) / max(abs(exact), 1e-8), tol["tol_relative_cvar"])
        record(key + "_primal_dual_gap", abs(obj - dual), 1e-7)
        record(
            key + "_dual_feasibility", max(0.0, -min(u), max(u) - cap, -min(v)), 1e-7
        )
        record(
            key + "_stationarity",
            max(abs(sum(u) - 1), np.max(np.abs(g + pen * (w - anchor)))),
            tol["tol_kkt_stationarity"],
        )
        record(
            key + "_complementarity",
            max(
                np.max(abs(u * (z - loss + eta))),
                np.max(abs((cap - u) * z)),
                np.max(abs(v * w)),
            ),
            1e-7,
        )


if __name__ == "__main__":
    raise SystemExit(audit(check, "verification_report.json"))
