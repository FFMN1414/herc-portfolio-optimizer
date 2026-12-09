"""Run one configured experiment in a new directory, with independent audit gates."""

import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(config, data, output, acquire=False):
    config, data, output = (Path(p).resolve() for p in (config, data, output))
    if not config.is_file():
        raise ValueError(f"Missing config: {config}")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(f"Choose a new or empty output directory: {output}")
    snapshot = output / "experiment.yaml"
    with snapshot.open("xb") as file:
        file.write(config.read_bytes())
    env = dict(
        os.environ,
        EXPERIMENT_CONFIG=str(snapshot),
        EXPERIMENT_DATA_DIR=str(data),
        EXPERIMENT_OUT_DIR=str(output),
        EXPERIMENT_PROCESSED_DIR=str(output / "processed"),
    )

    from common import load_config

    cfg = load_config(snapshot)
    scripts = []
    if acquire:
        if cfg["data"]["source"].startswith("Synthetic"):
            raise ValueError("The synthetic example is supplied locally")
        scripts.append("fetch_data")
    scripts.append("data_quality")
    if acquire:
        scripts.append("semantic_fetch")
    scripts.extend(
        [
            "semantic_embed",
            "model_a",
            "herc",
            "model_c",
            "cvar_opt",
            "evaluate_all",
            "audit_portfolio",
            "audit_semantics",
        ]
    )
    for script in scripts:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / (script + ".py"))],
            env=env,
            check=True,
        )
    summary = json.loads((output / "summary.json").read_text())
    print(f"Verified {len(summary['metrics'])} portfolios in {output}")
    return summary


def main(fresh=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT
        / "config"
        / ("experiment_fresh.yaml" if fresh else "experiment.yaml"),
    )
    parser.add_argument(
        "--data", type=Path, default=ROOT / ("data_fresh" if fresh else "data")
    )
    parser.add_argument("--out", type=Path, help="New or empty results directory")
    parser.add_argument(
        "--acquire",
        action="store_true",
        help="Download adjusted prices and SEC filings for the supplied configuration",
    )
    args = parser.parse_args()
    folder = args.out or ROOT / "runs" / datetime.datetime.now().strftime(
        "%Y%m%d-%H%M%S-%f"
    )
    try:
        summary = run(args.config, args.data, folder, args.acquire)
        if fresh:
            (folder / "summary_fresh.json").write_text(json.dumps(summary, indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Experiment stopped: {exc}\n")


if __name__ == "__main__":
    main()
