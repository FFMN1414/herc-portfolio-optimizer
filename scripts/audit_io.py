"""Shared audit report I/O and the release gate for a single experiment."""
import datetime
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import yaml
from filelock import FileLock

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(os.getenv("EXPERIMENT_CONFIG", ROOT / "config/experiment.yaml"))
DATA = Path(os.getenv("EXPERIMENT_DATA_DIR", ROOT / "data"))
OUT = Path(os.getenv("EXPERIMENT_OUT_DIR", ROOT / "outputs"))
PROCESSED = Path(
    os.getenv(
        "EXPERIMENT_PROCESSED_DIR",
        OUT / "processed" if (OUT / "processed").is_dir() else DATA / "processed",
    )
)
REPORTS = ("verification_report.json", "verification_report2.json")


def load(path):
    return json.loads(path.read_text())


def save(path, obj):
    payload = json.dumps(obj, indent=2, allow_nan=False)
    handle = tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def make_report(digest, records):
    passed = sum(r["status"] == "PASS" for r in records)
    return {
        "config_sha256": digest,
        "checks": records,
        "summary": {"n_pass": passed, "n_fail": len(records) - passed},
        "verdict": "PASS" if passed and passed == len(records) else "FAIL",
    }


def joint_summary(cfg, filename, report, directory):
    sibling = next(name for name in REPORTS if name != filename)
    path = directory / sibling
    if report["verdict"] != "PASS" or not path.is_file():
        return None
    other = load(path)
    if other["config_sha256"] != report["config_sha256"] or other["verdict"] != "PASS":
        return None
    return {
        "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "verdict": "PASS",
        "config_sha256": report["config_sha256"],
        "universe": cfg["universe"]["tickers"],
        "price_source": cfg["data"]["source"],
        "test_start": cfg["split"]["test_start"],
        "metrics": load(OUT / "metrics" / "comparison.json")["comparison"],
        "audits": {filename: report["summary"], sibling: other["summary"]},
    }


def audit(check, filename):
    config_bytes = CONFIG.read_bytes()
    digest = hashlib.sha256(config_bytes).hexdigest()
    records = []

    def record(name, residual, tolerance, context=None):
        finite = math.isfinite(residual) and math.isfinite(tolerance)
        records.append({
            "id": name,
            "status": "PASS" if finite and 0 <= residual <= tolerance else "FAIL",
            "residual": float(residual) if math.isfinite(residual) else None,
            "tolerance": float(tolerance) if math.isfinite(tolerance) else None,
            "detail": context,
        })

    def error(name, exc):
        records.append({"id": name, "status": "FAIL", "detail": f"{type(exc).__name__}: {exc}"})

    cfg = {}
    try:
        cfg = yaml.safe_load(config_bytes)
        check(cfg, record)
    except Exception as exc:
        error("inputs_or_execution", exc)

    directory = OUT / "verification"
    directory.mkdir(parents=True, exist_ok=True)
    summary_path = OUT / "summary.json"
    alias = OUT / "summary_fresh.json"
    with FileLock(str(directory / ".gate.lock")):
        report = make_report(digest, records)
        try:
            summary = joint_summary(cfg, filename, report, directory)
            if summary is not None:
                json.dumps(summary, allow_nan=False)
        except (KeyError, OSError, TypeError, ValueError) as exc:
            error("summary_inputs", exc)
            report = make_report(digest, records)
            summary = None
        if summary is None:
            summary_path.unlink(missing_ok=True)
            alias.unlink(missing_ok=True)
        save(directory / filename, report)
        if summary is not None:
            try:
                if alias.exists():
                    save(alias, summary)
                save(summary_path, summary)
            except OSError as exc:
                error("summary_publication", exc)
                report = make_report(digest, records)
                summary_path.unlink(missing_ok=True)
                alias.unlink(missing_ok=True)
                save(directory / filename, report)

    for entry in records:
        if entry["status"] == "FAIL":
            print(entry)
    counts = report["summary"]
    print(f"{filename}: {report['verdict']} ({counts['n_pass']} passed, {counts['n_fail']} failed)")
    return 0 if report["verdict"] == "PASS" else 1
