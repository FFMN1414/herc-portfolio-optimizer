#!/usr/bin/env python
"""Agent 1 (Phase 1): download daily adjusted-close prices from yfinance.

Outputs:
  data/raw/prices.csv        (dates x tickers, Adjusted Close, USD)
  data/raw/source_notes.json (source, retrieval time, period, conventions)

Rules: no silent filling; missing tickers are logged and simply absent from the
panel until data-quality decides their fate. Period is clipped to the declared
end date (the download end date is exclusive in yfinance).
"""
import datetime
import os
import sys
import time

import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_raw, load_config, log, write_json  # noqa: E402


def main():
    cfg = load_config()
    tickers = cfg["universe"]["tickers"]
    start = cfg["data"]["start"]
    end = cfg["data"]["end"]
    fetch_end = (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    df = None
    last_err = None
    for attempt in range(1, 4):
        try:
            df = yf.download(
                tickers, start=start, end=fetch_end,
                auto_adjust=False, actions=False, progress=False,
                threads=True, group_by="ticker",
            )
            if df is not None and not df.empty:
                break
        except Exception as e:  # noqa: BLE001 - record and retry
            last_err = repr(e)
        log("fetch", f"download attempt {attempt} failed: {last_err}")
        time.sleep(5)
    if df is None or df.empty:
        raise RuntimeError(f"yfinance returned no data for {tickers}: {last_err}")

    closes = {}
    for t in tickers:
        try:
            s = df[t]["Adj Close"].dropna()
            if len(s):
                closes[t] = s
            else:
                log("fetch", f"ticker {t}: empty series (all NaN)")
        except KeyError:
            log("fetch", f"ticker {t}: not present in download")
    prices = pd.DataFrame(closes).sort_index()
    prices = prices.loc[:pd.Timestamp(end)]  # clip to declared observation window

    os.makedirs(data_raw(), exist_ok=True)
    prices.to_csv(data_raw("prices.csv"))
    notes = {
        "source": cfg["data"]["source"],
        "retrieval_date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "requested_period": {"start": start, "end": end},
        "currency": cfg["universe"]["currency"],
        "price_adjustment": cfg["universe"]["price_adjustment"],
        "tickers_requested": tickers,
        "tickers_received": list(prices.columns),
        "n_rows": int(len(prices)),
        "yfinance_version": yf.__version__,
        "note": "Public Yahoo Finance API. Adjusted close includes dividend and split "
                "adjustments. Missing tickers are logged, never invented.",
    }
    write_json(notes, data_raw("source_notes.json"))
    log("fetch", f"downloaded {len(prices)} rows x {len(prices.columns)} tickers -> data/raw/prices.csv")
    print(prices.tail(2))


if __name__ == "__main__":
    main()
