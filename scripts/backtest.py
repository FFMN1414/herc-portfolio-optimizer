"""Close execution. Apply incoming positions to the day's return, then trade."""

import numpy as np
import pandas as pd


def build_rebalance_dates(returns_index, months, test_start):
    idx = pd.DatetimeIndex(returns_index).sort_values()
    selected = idx[(idx >= pd.Timestamp(test_start)) & idx.month.isin(months)]
    dates = selected[~selected.to_period("M").duplicated()]
    if not len(dates):
        raise ValueError("No rebalance dates within the test period")
    return dates


def training_window(returns, date, days):
    window = returns.loc[returns.index < date].tail(days)
    if len(window) != days or days < 2:
        raise ValueError(
            f"{date}: need {days} completed training returns, found {len(window)}"
        )
    return window


def run_backtest(rebal_weights, returns, cost_bps=0.0):
    """Turnover is gross purchases plus sales divided by wealth before trading."""
    if (
        not rebal_weights
        or not returns.index.is_unique
        or not returns.index.is_monotonic_increasing
    ):
        raise ValueError("Provide a nonempty schedule and unique, ordered return dates")
    if set(rebal_weights) - set(returns.index):
        raise ValueError("Rebalance dates must be observed trading dates")
    rate = cost_bps / 10000
    if not 0 <= rate < 0.1:
        raise ValueError(
            "Cost rate must be between zero and 1000 bps (exclusive upper limit)"
        )
    panel = returns.loc[min(rebal_weights) :]
    values = panel.to_numpy(dtype=float)
    if not np.isfinite(values).all() or np.any(values <= -1):
        raise ValueError("Asset returns must be finite and greater than -100%")
    held = np.zeros(panel.shape[1])
    rows, gross, net = [], [], []
    for day, daily in zip(panel.index, values, strict=True):
        gain = float(held @ daily)
        held = held * (1 + daily) / (1 + gain)
        fee = 0.0
        if day in rebal_weights:
            target = np.asarray(rebal_weights[day], dtype=float)
            if target.shape != held.shape:
                raise ValueError(f"weight vector length mismatch on {day}")
            if (
                not np.isfinite(target).all()
                or target.min() < -1e-9
                or abs(target.sum() - 1) > 1e-7
            ):
                raise ValueError(
                    f"Expected finite, long-only, fully invested weights on {day}"
                )
            # Solve the self-financing equation in units of pre-trade NAV.
            for _ in range(30):
                turnover = float(np.abs((1 - fee) * target - held).sum())
                updated_fee = rate * turnover
                if abs(fee - updated_fee) < 1e-15:
                    break
                fee = updated_fee
            fee = updated_fee
            rows.append({"date": day, "turnover": turnover, "cost": fee})
            held = target
        gross.append(gain)
        net.append((1 + gain) * (1 - fee) - 1)
    return (
        pd.Series(gross, index=panel.index),
        pd.Series(net, index=panel.index),
        pd.DataFrame(rows).set_index("date"),
    )
