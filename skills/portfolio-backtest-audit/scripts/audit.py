"""Reconcile a long-only close-to-close portfolio from dated targets and prices."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import sys
from pathlib import Path


def number(value, label):
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{label}: expected a number, got {value!r}") from exc
    if not math.isfinite(result) or isinstance(value, bool):
        raise ValueError(f"{label}: expected a finite number")
    return result


def table(raw, label):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    header = next(reader, [])
    if len(header) < 2 or header[0].lower() not in ("", "date"):
        raise ValueError(f"{label}: expected date followed by named numeric columns")
    names = header[1:]
    if any(not n.strip() or n != n.strip() for n in names) or len(set(names)) != len(names):
        raise ValueError(f"{label}: blank, padded or duplicate column name")
    rows = {}
    previous = ""
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f"{label} line {reader.line_num}: wrong number of fields")
        day = row[0]
        if dt.date.fromisoformat(day).isoformat() != day or day <= previous:
            raise ValueError(f"{label}: expected unique increasing YYYY-MM-DD dates at {day}")
        rows[day] = {n: number(v, f"{label} {day} {n}") for n, v in zip(names, row[1:])}
        previous = day
    if not rows:
        raise ValueError(f"{label}: empty data")
    return names, rows


def trade(value, holdings, weights, rate):
    # Work per unit of pre-trade wealth so root accuracy is independent of account size.
    drift = [v / value for v in holdings]

    def turnover(fee):
        return math.fsum(abs(w * (1 - fee) - old) for w, old in zip(weights, drift))

    lo, hi = 0.0, 1.0
    if rate and turnover(0.0):
        for _ in range(60):
            mid = (lo + hi) / 2
            if mid < rate * turnover(mid):
                lo = mid
            else:
                hi = mid
    fee = lo * value
    return fee, turnover(lo) * value


def tail_loss(returns, alpha):
    # Each daily loss has equal probability. Include only the needed boundary mass.
    losses = sorted((-r for r in returns), reverse=True)
    mass = len(losses) * (1 - alpha)
    count = int(mass)
    remainder = mass - count
    boundary = remainder * losses[count] if remainder else 0.0
    return (math.fsum(losses[:count]) + boundary) / mass


def replay(prices, targets, assets, capital, bps, alpha):
    first = next(iter(targets))
    shares = [0.0] * len(assets)
    cash = previous = peak = capital
    drawdown = 0.0
    returns, ledger = [], []
    for day, row in prices.items():
        if day < first:
            continue
        marks = [row[name] for name in assets]
        holdings = [q * p for q, p in zip(shares, marks)]
        before = math.fsum(holdings) + cash
        after = before
        fee = traded = 0.0
        orders = {}
        if day in targets:
            weights = [targets[day][name] for name in assets]
            total = math.fsum(weights)
            if min(weights) < 0 or abs(total - 1) > 1e-10:
                raise ValueError(f"weights {day}: expected long-only weights summing to one, got {total}")
            weights = [w / total for w in weights]
            fee, traded = trade(before, holdings, weights, bps / 10000)
            after -= fee
            shares = [after * w / p for w, p in zip(weights, marks)]
            orders = {name: after * w - old for name, w, old in zip(assets, weights, holdings)}
            cash = 0.0
        if not math.isfinite(after) or after <= 0:
            raise ValueError(f"portfolio value outside supported numerical range on {day}")
        returns.append(after / previous - 1)
        peak = max(after, peak)
        drawdown = min(drawdown, after / peak - 1)
        ledger.append(dict(date=day, pretrade_nav=before, net_nav=after, fee=fee,
                           traded_value=traded, orders=orders, net_return=returns[-1]))
        previous = after
    metrics = dict(ending_nav=previous, total_return=previous / capital - 1,
                   max_drawdown=drawdown, daily_cvar=tail_loss(returns, alpha),
                   total_fees=math.fsum(r["fee"] for r in ledger))
    return ledger, metrics


def unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate metric name: {name}")
        result[name] = value
    return result


def compare(label, claimed, rebuilt, tolerance):
    difference = claimed - rebuilt
    return dict(field=label, claimed=claimed, rebuilt=rebuilt, difference=difference,
                tolerance=tolerance, passed=abs(difference) <= tolerance)


def audit(args):
    capital = number(args.capital, "capital")
    bps = number(args.fee_bps, "fee-bps")
    alpha = number(args.alpha, "alpha")
    if capital <= 0 or not 0 <= bps < 10000 or not 0 < alpha < 1:
        raise ValueError("require positive capital, 0 <= fee-bps < 10000, and 0 < alpha < 1")
    hashes = {}

    def read(path, role):
        raw = path.read_bytes()
        hashes[role] = hashlib.sha256(raw).hexdigest()
        return raw

    assets, prices = table(read(args.prices, "prices"), "prices")
    names, weights = table(read(args.weights, "weights"), "weights")
    if set(names) != set(assets):
        raise ValueError("prices and weights must identify exactly the same assets")
    if weights.keys() - prices.keys():
        raise ValueError("weight dates missing from prices: " + ", ".join(sorted(weights.keys() - prices.keys())))
    for day, row in prices.items():
        if min(row.values()) <= 0:
            raise ValueError(f"prices {day}: prices must be positive")
    ledger, metrics = replay(prices, weights, assets, capital, bps, alpha)
    checks = []
    if args.claimed_nav:
        fields, claims = table(read(args.claimed_nav, "claimed_nav"), "claimed NAV")
        if fields != ["net_nav"] or list(claims) != [r["date"] for r in ledger]:
            raise ValueError("claimed NAV must contain date,net_nav and cover every audited date")
        for row in ledger:
            day = row["date"]
            checks.append(dict(date=day, **compare("net_nav", claims[day]["net_nav"], row["net_nav"], 0.005)))
    if args.claimed_metrics:
        claims = json.loads(read(args.claimed_metrics, "claimed_metrics"), object_pairs_hook=unique_fields)
        if not isinstance(claims, dict) or not claims or claims.keys() - metrics.keys():
            raise ValueError("claimed metrics must be a nonempty JSON object with supported metric names")
        for key, value in claims.items():
            tol = 0.005 if key in ("ending_nav", "total_fees") else 1e-8
            checks.append(compare(key, number(value, key), metrics[key], tol))
    failures = [c for c in checks if not c["passed"]]
    verdict = "FAIL" if failures else ("PASS" if checks else "RECONSTRUCTED")
    return dict(schema_version=1, verdict=verdict, input_sha256=hashes,
                assumptions=dict(capital=capital, one_way_bps=bps, cvar_confidence=alpha,
                                 execution="close after existing holdings earn the day return"),
                dates=len(ledger), metrics=metrics, first_difference=next(iter(failures), None),
                checks=checks, daily_ledger=ledger)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("prices", "weights", "claimed-nav", "claimed-metrics"):
        parser.add_argument("--" + flag, type=Path, required=flag in ("prices", "weights"))
    parser.add_argument("--capital", type=float, required=True)
    parser.add_argument("--fee-bps", type=float, required=True)
    parser.add_argument("--alpha", type=float, default=0.95)
    args = parser.parse_args()
    try:
        result = audit(args)
        payload = json.dumps(result, indent=2, allow_nan=False)
    except (ValueError, OSError, csv.Error, ArithmeticError) as exc:
        print(json.dumps(dict(schema_version=1, verdict="INVALID", reason=str(exc))))
        return 2
    print(payload)
    return int(result["verdict"] == "FAIL")


if __name__ == "__main__":
    sys.exit(main())
