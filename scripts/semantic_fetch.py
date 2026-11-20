"""Select timely SEC filings and extract substantive Item 1 business text."""

import argparse
import datetime
import hashlib
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import requests
from lxml import html

from backtest import build_rebalance_dates
from common import data_proc, data_raw, load_config, log, sha256, write_json

SEC = "https://www.sec.gov"
START = re.compile(r"\bitem\s*1\b[\s.:\-–—]*b\s*u\s*s\s*i\s*n\s*e\s*s\s*s\b", re.I)
END = re.compile(
    r"\bitem\s*(?:1\s*a\b[\s.:\-–—]*r\s*i\s*s\s*k\s+f\s*a\s*c\s*t\s*o\s*r\s*s|1\s*b\b[\s.:\-–—]*unresolved|2\b[\s.:\-–—]*properties)",
    re.I,
)

REFERENCE_PREFIX = re.compile(
    r"""\b(?:see(?: also)?|review|refer(?:red)? to|under|in|of|and|through)\s+"""
    r"""(?:part\s+i[,:]?\s*)?[“"'‘]?$""", re.I,
)
REFERENCE_SUFFIX = re.compile(
    r"""[”"'’]?[\s,:–—-]*(?:herein|above|below|for (?:more|additional)|of this)\b""", re.I,
)


def extract_item1(raw, cap=12000):
    if isinstance(raw, bytes) and not raw.isascii() and not re.search(
        br"(?:charset|encoding)\s*=", raw[:4096], re.I
    ):
        # lxml defaults to Latin-1 for undeclared HTML, including UTF-8 curly quotes.
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            pass
    document = html.fromstring(raw)
    for element in document.xpath('//script|//style|//*[local-name()="ix:hidden"]'):
        element.drop_tree()
    text = " ".join(" ".join(document.itertext()).split())
    for heading in START.finditer(text):
        following = text[heading.end() :]
        # A page number immediately following the title identifies the contents.
        if re.match(r"^[\s.:]*(?:\d+\b|on page\b)", following, re.I):
            continue
        # References within the business narrative often repeat the next title.
        boundary = next(
            (m for m in END.finditer(following)
             if not REFERENCE_PREFIX.search(following[max(0, m.start() - 65):m.start()])
             and not REFERENCE_SUFFIX.match(following, m.end())),
            None,
        )
        if boundary is None:
            continue
        section = following[: boundary.start()].strip(" .:")
        if len(section.split()) < 160 or START.search(section[:600]):
            continue
        if not re.search(
            r"\b(?:business|services?|products?|customers?|operations?|markets?|industries|segments?)\b",
            section[:4500],
            re.I,
        ):
            continue
        return section[:cap], len(section) > cap
    raise ValueError(
        "No substantive Item 1 Business section with a following item heading"
    )


def latest(filings, trade_date):
    eligible = [e for e in filings if e["filing_date"] < trade_date]
    if not eligible:
        raise ValueError(f"No 10-K filed before {trade_date}")
    return max(eligible, key=lambda e: (e["filing_date"], e["accession"]))


def get(url):
    contact = os.getenv("SEC_USER_AGENT")
    if not contact:
        raise ValueError(
            "Set SEC_USER_AGENT to your name and contact email for a live SEC download"
        )
    time.sleep(0.25)
    response = requests.get(url, headers={"User-Agent": contact}, timeout=45)
    response.raise_for_status()
    return response


def live_filings(cik, first, last):
    data = get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json").json()[
        "filings"
    ]
    batches = [data["recent"]]
    for batch in data["files"]:
        if batch["filingFrom"] <= last and batch["filingTo"] >= str(int(first[:4]) - 2):
            batches.append(
                get("https://data.sec.gov/submissions/" + batch["name"]).json()
            )
    entries = []
    for rows in batches:
        for form, day, acc, doc in zip(
            rows["form"],
            rows["filingDate"],
            rows["accessionNumber"],
            rows["primaryDocument"],
            strict=True,
        ):
            if form == "10-K" and day < last:
                url = (
                    f"{SEC}/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"
                )
                entries.append({"filing_date": day, "accession": acc, "doc_url": url})
    return entries


def main(cached_html=False):
    cfg = load_config()
    directory = Path(data_raw()).parent / "semantic"
    cache = directory / "html_cache"
    cache.mkdir(parents=True, exist_ok=True)
    returns = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    dates = [
        d.date().isoformat()
        for d in build_rebalance_dates(
            returns.index, cfg["rebalance"]["months"], cfg["split"]["test_start"]
        )
    ]
    if not dates:
        raise ValueError("No rebalance dates")
    if cached_html:
        catalog = json.loads((directory / "descriptions.json").read_text())
        prior = json.loads((directory / "sources.json").read_text())
        ciks = prior["ciks"]
        retrieved = prior["retrieval_date_utc"]
    else:
        listings = get(SEC + "/files/company_tickers.json").json()
        ciks = {row["ticker"]: str(row["cik_str"]) for row in listings.values()}
        ciks["XOM"] = "34088"
        missing = set(returns) - ciks.keys()
        if missing:
            raise ValueError(f"Missing SEC CIK for {sorted(missing)}")
        ciks = {t: ciks[t] for t in returns}
        catalog = {t: live_filings(ciks[t], dates[0], dates[-1]) for t in returns}
        retrieved = datetime.datetime.now(datetime.timezone.utc).isoformat()
    descriptions = {}
    for ticker in returns:
        selected = {
            latest(catalog[ticker], day)["accession"]: latest(catalog[ticker], day)
            for day in dates
        }
        entries = []
        for acc, filing in selected.items():
            path = cache / f"{ticker}_{acc}.html"
            if not path.exists() and not cached_html:
                path.write_bytes(get(filing["doc_url"]).content)
            try:
                raw = path.read_bytes()
                text, truncated = extract_item1(raw, cfg["semantic"]["text_cap_chars"])
            except (ValueError, FileNotFoundError) as exc:
                raise ValueError(
                    f"{ticker} {acc} ({filing['doc_url']}): {exc}"
                ) from exc
            entries.append(
                {
                    **{k: filing[k] for k in ("accession", "filing_date", "doc_url")},
                    "text": text,
                    "chars": len(text),
                    "truncated": truncated,
                    "html_sha256": hashlib.sha256(raw).hexdigest(),
                    "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                }
            )
        descriptions[ticker] = entries
    dest = directory / "descriptions.json"
    write_json(descriptions, dest)
    write_json(ciks, directory / "ciks.json")
    write_json(
        {
            "retrieval_date_utc": retrieved,
            "extracted_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source": "SEC EDGAR original 10-K primary documents, Item 1 Business",
            "ciks": ciks,
            "counts": {t: len(e) for t, e in descriptions.items()},
            "valid_trade_dates": dates,
            "as_of": "Latest known 10-K with filing date strictly before trading date",
            "descriptions_sha256": sha256(dest),
        },
        directory / "sources.json",
    )
    log(
        "semantic_fetch",
        f"Extracted {sum(map(len, descriptions.values()))} active filings for {len(dates)} trades",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cached-html",
        action="store_true",
        help="Re-extract the locally archived primary filings",
    )
    main(parser.parse_args().cached_html)
