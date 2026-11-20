"""Recreate the fictional four-asset input panel and text features for the worked case."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/synthetic"
BUSINESSES = {
    "SIMBANK": (
        "commercial banking",
        "working capital loans and deposit accounts",
        "regional manufacturers",
        "deposit branches and loan offices",
        "credit losses and changes in funding costs",
    ),
    "SIMCHIP": (
        "semiconductor design",
        "power management chips and integrated circuits",
        "industrial equipment makers",
        "design centers and contract foundries",
        "wafer shortages and slow design wins",
    ),
    "SIMFOOD": (
        "food processing",
        "frozen vegetables and packaged fruit",
        "regional grocery chains",
        "packing plants and cold storage warehouses",
        "poor harvests and higher refrigeration costs",
    ),
    "SIMRAIL": (
        "freight transport",
        "rail freight and intermodal shipments",
        "shippers and port operators",
        "rail terminals and switching yards",
        "fuel prices and network congestion",
    ),
}


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2))


def main():
    for name in ("raw", "semantic"):
        (BASE / name).mkdir(parents=True, exist_ok=True)
    tickers = list(BUSINESSES)
    days = pd.bdate_range("2023-07-03", "2024-07-12")
    rng = np.random.default_rng(4000)
    shocks = rng.normal(0.0002, 0.006, (len(days), 1)) + rng.normal(
        0, 0.009, (len(days), len(tickers))
    )
    prices = pd.DataFrame(
        100 * np.exp(shocks.cumsum(axis=0)), index=days, columns=tickers
    )
    prices.index.name = "Date"
    prices.to_csv(BASE / "raw/prices.csv")
    cfg = yaml.safe_load((ROOT / "config/experiment.yaml").read_text())
    source = "Synthetic fixed-seed price panel and fictional issuer descriptions"
    period = {"start": "2023-07-03", "end": "2024-07-12"}
    cfg["data"].update(source=source, **period)
    cfg["universe"].update(
        tickers=tickers, price_adjustment="Simulated prices, no corporate actions"
    )
    cfg["semantic"]["source"] = "fictional business descriptions"
    cfg["split"].update(test_start="2024-01-01", train_window_years=0.25)
    (BASE / "experiment.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    save(
        BASE / "raw/source_notes.json",
        dict(
            source=source,
            seed=4000,
            requested_period=period,
            calendar="Weekdays including holidays",
            currency="Simulated USD",
        ),
    )
    desc = {}
    for ticker, (industry, products, buyers, sites, risks) in BUSINESSES.items():
        text = (
            f"This fictional issuer operates in {industry}. Its principal activities are {products}. "
            f"The people purchasing these services work at {buyers}. New customers evaluate the issuer on "
            f"its delivery record and capacity. The company operates {sites} and uses those facilities "
            f"to deliver {products}. Its sales staff negotiate agreements directly with {buyers}. "
            f"The contracts cover the quantity purchased and the timing of delivery. Changes in the "
            f"volume ordered by {buyers} affect the use of available facilities. The main sources of "
            f"uncertainty for the company are {risks}. Management monitors the cost of running {sites} "
            f"when it considers expanding its activities. Spending on new capacity depends on signed "
            f"customer commitments and the expected demand for {products}. Existing customers in "
            f"the region can also buy from other companies that specialize in {industry}. "
            f"Most operating employees provide services at {sites}. The directors review risks "
            f"arising from {risks} when they plan next year's spending. The business description "
            f"and all dates and figures in this small worked example were created for software testing."
        )
        desc[ticker] = [
            dict(
                text=text,
                chars=len(text),
                truncated=False,
                accession="fictional-" + ticker,
                filing_date="2023-06-30",
                doc_url="examples/make_example.py",
                text_sha256=hashlib.sha256(text.encode()).hexdigest(),
            )
        ]
    save(BASE / "semantic/descriptions.json", desc)
    notes = dict(
        source=source, valid_trade_dates=["2024-01-01", "2024-04-01", "2024-07-01"]
    )
    vectors = BASE / "semantic/example_vectors.json"
    if vectors.is_file():
        raw = vectors.read_bytes()
        cache = json.loads(raw)
        expected = {
            f"{ticker}:{entry['accession']}": entry["text_sha256"]
            for ticker, entries in desc.items() for entry in entries
        }
        if set(expected) == set(cache) and all(
            cache[key].get("text_sha256") == digest for key, digest in expected.items()
        ):
            notes["example_vectors_sha256"] = hashlib.sha256(raw).hexdigest()
    save(BASE / "semantic/sources.json", notes)


if __name__ == "__main__":
    main()
