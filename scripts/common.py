"""Shared utilities for the HERC+CVaR pipeline: config loading, logging, hashing, JSON I/O."""

import datetime
import hashlib
import json
import os

import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "experiment.yaml")


def _env(name, default):
    return os.environ.get(name) or default


def load_config(path=None):
    p = path or _env("EXPERIMENT_CONFIG", CONFIG_PATH)
    with open(p, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    constraints = cfg["constraints"]
    if (
        constraints["max_weight"] != 1
        or not constraints["long_only"]
        or not constraints["fully_invested"]
        or constraints["allow_leverage"]
        or constraints["allow_short"]
    ):
        raise ValueError(
            "Supported constraints are long-only, fully invested, max_weight=1 and no leverage"
        )
    tickers = cfg["universe"]["tickers"]
    if len(set(tickers)) != len(tickers) or len(tickers) < 2:
        raise ValueError("Specify at least two unique tickers")
    sem = cfg["semantic"]
    sem["blend_lambda_grid"] = [float(x) for x in sem["blend_lambda_grid"]]
    sem["herc_lambda"] = float(sem["herc_lambda"])
    grid = sem["blend_lambda_grid"]
    if (
        len(set(grid)) != len(grid)
        or any(not 0 <= x <= 1 for x in grid)
        or 0.0 not in grid
        or sem["herc_lambda"] not in grid
    ):
        raise ValueError(
            "The distinct lambda grid must lie in [0,1] and include 0 and the main blend"
        )
    if (
        not 0 < cfg["metrics"]["cvar_alpha"] < 1
        or cfg["cvar_opt"]["anchor_penalty"] <= 0
    ):
        raise ValueError(
            "Use a confidence level between zero and one and a positive anchor penalty"
        )
    levels = cfg["cvar_opt"].get("alpha_grid")
    if (not isinstance(levels, list)
        or any(isinstance(x, bool) or not isinstance(x, (float, int)) or not 0 < x < 1 for x in levels)
        or len(set(levels)) != len(levels)
        or cfg["metrics"]["cvar_alpha"] not in levels):
        raise ValueError("alpha_grid must contain distinct levels in (0,1) including metrics.cvar_alpha")
    if cfg["split"]["train_window_years"] <= 0:
        raise ValueError("Training window must be positive")
    return cfg


def _data_root():
    return _env("EXPERIMENT_DATA_DIR", os.path.join(PROJECT_ROOT, "data"))


def _out_root():
    return _env("EXPERIMENT_OUT_DIR", os.path.join(PROJECT_ROOT, "outputs"))


def out(*parts):
    return os.path.join(_out_root(), *parts)


def data_raw(*parts):
    return os.path.join(_data_root(), "raw", *parts)


def data_proc(*parts):
    return os.path.join(
        _env("EXPERIMENT_PROCESSED_DIR", os.path.join(_data_root(), "processed")),
        *parts,
    )


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str)
    return path


def log(step, message, extra=None):
    """Append one line to outputs/logs/run_log.jsonl and print it (evidence trail)."""
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "step": step,
        "message": message,
    }
    if extra:
        entry["extra"] = extra
    log_dir = out("logs")
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, "run_log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\n")
    print(f"[{step}] {message}")
    return entry
