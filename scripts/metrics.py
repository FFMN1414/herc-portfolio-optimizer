"""Daily empirical expected shortfall and performance measures."""

import numpy as np


def cvar_loss(returns, alpha=0.95):
    r = np.asarray(returns, dtype=float)
    if r.ndim != 1 or not len(r) or not np.isfinite(r).all():
        raise ValueError("CVaR needs a nonempty, finite vector of daily returns")
    if not 0 < alpha < 1:
        raise ValueError("CVaR confidence must be between 0 and 1")
    q = (1 - alpha) * len(r)
    # Exactly q observations of tail probability, including a fractional boundary.
    tail_weights = np.clip(q - np.arange(len(r)), 0, 1)
    return float(-np.sort(r) @ tail_weights / q)


def max_drawdown(returns):
    nav = np.r_[1.0, np.cumprod(1 + np.asarray(returns))]
    return float(np.min(nav / np.maximum.accumulate(nav) - 1))


def metrics_summary(returns, weights_list, schedule, ann=252, rf=0.0, cvar_alpha=0.95):
    r = np.asarray(returns, dtype=float)
    vol = float(r.std(ddof=1) * np.sqrt(ann))
    daily_rf = np.expm1(np.log1p(rf) / ann)
    return {
        "n_days": len(r),
        f"cvar{100 * cvar_alpha:g}_daily": cvar_loss(r, cvar_alpha),
        "max_drawdown": max_drawdown(r),
        "ann_vol": vol,
        "ann_return": float(np.expm1(np.log1p(r).sum() * ann / len(r))),
        "sharpe": float((r.mean() - daily_rf) * ann / vol) if vol > 0 else None,
        "total_turnover": float(schedule.turnover.iloc[1:].sum()),
        "avg_hhi": float(np.mean([np.dot(w, w) for w in weights_list])),
    }
