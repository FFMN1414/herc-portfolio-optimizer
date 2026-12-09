"""Lifecycle of independent checker reports and the joint release summary."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_io


@pytest.fixture
def gate(tmp_path, monkeypatch):
    config = tmp_path / "experiment.yaml"
    config.write_text("universe: {tickers: [A, B]}\ndata: {source: test}\nsplit: {test_start: '2020-01-01'}\n")
    (tmp_path / "metrics").mkdir()
    (tmp_path / "metrics/comparison.json").write_text('{"comparison": {"A": {}}}')
    monkeypatch.setattr(audit_io, "OUT", tmp_path)
    monkeypatch.setattr(audit_io, "CONFIG", config)
    monkeypatch.setattr(audit_io, "DATA", tmp_path / "inputs")
    monkeypatch.setattr(audit_io, "PROCESSED", tmp_path / "processed")
    return tmp_path


A = "verification_report.json"
B = "verification_report2.json"


def check(name, residual=0):
    return audit_io.audit(lambda cfg, record: record("known", residual, 0), name)


@pytest.mark.parametrize("first,second", [(A, B), (B, A)])
def test_order_and_retry(gate, first, second):
    summary = gate / "summary.json"
    assert check(first) == 0 and not summary.exists()
    assert check(second) == 0
    assert json.loads(summary.read_text())["verdict"] == "PASS"
    (gate / "summary_fresh.json").write_bytes(summary.read_bytes())
    assert check(first, 1) == 1
    assert not summary.exists() and not (gate / "summary_fresh.json").exists()
    assert check(first) == 0
    assert json.loads(summary.read_text())["verdict"] == "PASS"


def test_stale_sibling(gate):
    assert check(A) == 0
    assert check(B) == 0
    with (gate / "experiment.yaml").open("a") as f:
        f.write("# new version\n")
    assert check(B) == 0 and not (gate / "summary.json").exists()
    assert check(A) == 0 and (gate / "summary.json").exists()


def test_missing_comparison_records_failure(gate):
    assert check(A) == 0
    (gate / "metrics/comparison.json").unlink()
    assert check(B) == 1
    assert json.loads((gate / "verification" / B).read_text())["verdict"] == "FAIL"
    assert not (gate / "summary.json").exists()


def test_negative_infinity_has_json_failure_record(gate):
    assert check(A, float("-inf")) == 1
    report = json.loads((gate / "verification" / A).read_text())
    assert report["checks"][0]["residual"] is None


def test_summary_write_error_is_reported(gate, monkeypatch):
    assert check(A) == 0
    original = audit_io.save

    def reject_summary(path, value):
        if path.name == "summary.json":
            raise OSError("test publication failure")
        original(path, value)

    monkeypatch.setattr(audit_io, "save", reject_summary)
    assert check(B) == 1 and not (gate / "summary.json").exists()
    report = json.loads((gate / "verification" / B).read_text())
    assert report["checks"][-1]["id"] == "summary_publication"
    assert report["verdict"] == "FAIL"


@pytest.mark.parametrize("relative", [
    "inputs/raw/prices.csv", "inputs/semantic/sources.json", "processed/returns.csv",
    "weights/model.csv", "cvar/sensitivity/certificate.json", "metrics/comparison.json",
])
def test_same_config_changed_artifact_requires_both_audits(gate, relative):
    path = gate / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("original")
    assert check(A) == check(B) == 0
    path.write_bytes(path.read_bytes() + b"\n")
    assert check(B) == 0
    assert not (gate / "summary.json").exists()
    assert check(A) == 0
    directory = gate / "verification"
    identity = hashlib.sha256((directory / "artifact_manifest.json").read_bytes()).hexdigest()
    for result in [directory / A, directory / B, gate / "summary.json"]:
        assert audit_io.load(result)["manifest_sha256"] == identity


def test_change_during_check_and_legacy_sibling(gate):
    assert check(A) == 0
    directory = gate / "verification"
    old = audit_io.load(directory / A)
    del old["manifest_sha256"]
    audit_io.save(directory / A, old)
    assert check(B) == 0
    assert not (gate / "summary.json").exists()

    def change_result(cfg, record):
        (gate / "metrics/comparison.json").write_text('{"comparison":{"changed":true}}')
        record("local", 0, 0)

    assert audit_io.audit(change_result, A) == 1
    assert not (gate / "summary.json").exists()


def test_runner_uses_frozen_configuration(tmp_path, monkeypatch):
    import run
    original = Path(__file__).resolve().parents[1] / "examples/synthetic/experiment.yaml"
    config = tmp_path / "user.yaml"
    config.write_bytes(original.read_bytes())
    out = tmp_path / "result"
    calls = []

    def run_child(cmd, env, check):
        config.write_text("modified: true\n")
        child_config = Path(env["EXPERIMENT_CONFIG"])
        assert child_config == out / "experiment.yaml"
        assert child_config.read_bytes() == original.read_bytes()
        calls.append(Path(cmd[-1]).name)
        (out / "summary.json").write_text('{"metrics": {}}')

    monkeypatch.setattr(run.subprocess, "run", run_child)
    run.run(config, tmp_path, out)
    assert calls[-2:] == ["audit_portfolio.py", "audit_semantics.py"]
