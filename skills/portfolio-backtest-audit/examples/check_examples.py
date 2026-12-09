"""Replay the shipped examples from an extracted skill. Requires only Python."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(folder, capital, fee, option, claim):
    data = ROOT / "examples" / folder
    args = [sys.executable, "-I", "-S", str(ROOT / "scripts/audit.py"),
            "--prices", str(data / "prices.csv"), "--weights", str(data / "weights.csv"),
            "--capital", str(capital), "--fee-bps", str(fee), option, str(data / claim)]
    result = subprocess.run(args, capture_output=True, text=True)
    return result.returncode, json.loads(result.stdout)


def main():
    expected = [
        ("vectorbt-holding", 100, 0, "--claimed-metrics", "claimed-metrics.json", 0, "PASS", 500),
        ("fee-rebalance", 10100, 100, "--claimed-nav", "claimed-nav.csv", 0, "PASS", 9000),
        ("fee-rebalance", 10100, 100, "--claimed-nav", "omitted-fee-nav.csv", 1, "FAIL", 9000),
    ]
    for folder, capital, fee, option, claim, code, verdict, nav in expected:
        actual_code, report = run(folder, capital, fee, option, claim)
        if (actual_code, report["verdict"], round(report["metrics"]["ending_nav"], 2)) != (code, verdict, nav):
            raise ValueError(f"Unexpected outcome for {claim}: {report}")
        if verdict == "FAIL":
            first = report["first_difference"]
            if (first["date"], round(first["difference"], 2)) != ("2024-01-03", 200):
                raise ValueError(f"Wrong first discrepancy: {first}")
        print(f"{folder}/{claim}: observed {verdict}, exit {actual_code}, ending NAV {nav}")


if __name__ == "__main__":
    main()
