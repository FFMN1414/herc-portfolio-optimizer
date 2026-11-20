"""Validate the fixed, configured price universe without future-based asset selection."""

import datetime
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_proc, data_raw, load_config, log, out, sha256, write_json  # noqa: E402


def longest_flat_run(prices):
    groups = prices.ne(prices.shift()).cumsum()
    return int(prices.groupby(groups).size().max())


def main():
    cfg = load_config()
    with open(data_raw("source_notes.json"), encoding="utf-8") as f:
        notes = json.load(f)
    coverage = notes["requested_period"]
    if cfg["data"]["start"] < coverage["start"] or cfg["data"]["end"] > coverage["end"]:
        raise ValueError(
            "Configured period exceeds the price snapshot. Acquire prices for the requested period."
        )
    prices = pd.read_csv(data_raw("prices.csv"), index_col=0, parse_dates=True)
    if (
        not isinstance(prices.index, pd.DatetimeIndex)
        or prices.index.hasnans
        or not prices.index.is_unique
    ):
        raise ValueError("Raw prices need unique valid trading dates")
    tickers = sorted(cfg["universe"]["tickers"])
    missing = set(tickers) - set(prices)
    if missing:
        raise ValueError(f"Requested tickers missing from prices: {sorted(missing)}")
    prices = prices.sort_index().loc[cfg["data"]["start"] : cfg["data"]["end"], tickers]
    if (
        prices.empty
        or not np.isfinite(prices.to_numpy()).all()
        or (prices <= 0).any().any()
    ):
        raise ValueError(
            "Each requested ticker needs finite positive prices on every observed date"
        )
    checks = {
        "duplicate_dates": 0,
        "first_date": str(prices.index[0].date()),
        "last_date": str(prices.index[-1].date()),
        "declared_start": cfg["data"]["start"],
        "declared_end": cfg["data"]["end"],
        "tickers_dropped": [],
        "tickers_kept": tickers,
        "dates_dropped_for_any_nan": 0,
    }
    stale = {ticker: longest_flat_run(prices[ticker]) for ticker in prices}
    checks["max_consecutive_identical_close_by_ticker"] = stale
    checks["stale_threshold_days"] = cfg["data"]["stale_threshold_days"]
    checks["stale_flags"] = {
        t: v for t, v in stale.items() if v >= cfg["data"]["stale_threshold_days"]
    }

    if checks["stale_flags"]:
        log("data_quality", f"Warning: consecutive identical closes: {checks['stale_flags']}")

    aligned = prices

    returns = aligned.pct_change(fill_method=None).iloc[1:]
    checks["n_obs"] = int(len(returns))
    checks["panel_shape"] = list(returns.shape)

    os.makedirs(data_proc(), exist_ok=True)
    aligned.to_csv(data_proc("prices_aligned.csv"))
    returns.to_csv(data_proc("returns.csv"))

    report = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "checks": checks,
        "files": {
            "raw_prices": {
                "root": "input_data",
                "path": "raw/prices.csv",
                "sha256": sha256(data_raw("prices.csv")),
            },
            "prices_aligned": {
                "root": "processed",
                "path": "prices_aligned.csv",
                "sha256": sha256(data_proc("prices_aligned.csv")),
            },
            "returns": {
                "root": "processed",
                "path": "returns.csv",
                "sha256": sha256(data_proc("returns.csv")),
            },
        },
        "missing_data_rule": "Abort on missing or nonpositive prices for the fixed universe",
    }
    write_json(report, out("data_quality", "data_quality.json"))
    log(
        "data_quality",
        f"panel {returns.shape}; fixed universe; "
        f"dropped dates={checks['dates_dropped_for_any_nan']}",
    )
    return report


if __name__ == "__main__":
    main()
