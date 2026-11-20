"""Embed validated filing excerpts in short passages and build dated distance matrices."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastembed import TextEmbedding
from fastembed.common.utils import define_cache_dir
from huggingface_hub import snapshot_download

from backtest import build_rebalance_dates
from common import data_proc, data_raw, load_config, log, out, sha256, write_json
from semantic_fetch import latest

MODEL = "BAAI/bge-small-en-v1.5"
REPO = "Qdrant/bge-small-en-v1.5-onnx-Q"
REVISION = "aa8f8b060edb00e03bfdd08813a2949946c8ba55"
WORDS = 140


def model_instance():
    cache = define_cache_dir(None)
    local = cache / ("models--" + REPO.replace("/", "--")) / "snapshots" / REVISION
    if not (local / "model_optimized.onnx").is_file():
        local = Path(snapshot_download(REPO, revision=REVISION, cache_dir=str(cache)))
    return TextEmbedding(
        MODEL,
        specific_model_path=str(local),
        threads=2,
        providers=["CPUExecutionProvider"],
    )


def chord_distance(vectors):
    cosine = np.clip(vectors @ vectors.T, -1, 1)
    distance = np.sqrt(np.maximum(0, (1 - cosine) / 2))
    np.fill_diagonal(distance, 0)
    return distance


def main():
    cfg = load_config()
    if cfg["semantic"]["embed_model"] != MODEL:
        raise ValueError(f"This version supports the pinned {MODEL} encoder")
    directory = Path(data_raw()).parent / "semantic"
    descriptions = json.loads((directory / "descriptions.json").read_text())
    panel = pd.read_csv(data_proc("returns.csv"), index_col=0, parse_dates=True)
    dates = [
        d.date().isoformat()
        for d in build_rebalance_dates(
            panel.index, cfg["rebalance"]["months"], cfg["split"]["test_start"]
        )
    ]
    sources = json.loads((directory / "sources.json").read_text())
    if set(dates) - set(sources["valid_trade_dates"]):
        raise ValueError(
            "Filing snapshot does not cover these trade dates. Refresh filings for this schedule."
        )
    tickers = list(panel.columns)
    active, needed = {}, {}
    for day in dates:
        selected = {t: latest(descriptions[t], day) for t in tickers}
        active[day] = {
            t: {k: e[k] for k in ("accession", "filing_date", "text_sha256")}
            for t, e in selected.items()
        }
        for t, e in selected.items():
            key = f"{t}:{e['accession']}"
            if hashlib.sha256(e["text"].encode()).hexdigest() != e["text_sha256"]:
                raise ValueError(
                    f"Changed filing text for {key}. Re-extract the source filing."
                )
            needed[key] = (t, e)
    path = Path(out("semantic", "embeddings.json"))
    old = json.loads(path.read_text()) if path.exists() else {}
    features = directory / "example_vectors.json"
    if sources.get("example_vectors_sha256"):
        if sha256(features) != sources.get("example_vectors_sha256"):
            raise ValueError("Example feature file does not match its recorded hash")
        old.update(json.loads(features.read_text()))
    embeddings, encoder = {}, None
    n_reused = 0
    for key, (ticker, entry) in needed.items():
        record = old.get(key, {})
        if (
            record.get("text_sha256"),
            record.get("model_revision"),
            record.get("words_per_chunk"),
        ) == (entry["text_sha256"], REVISION, WORDS):
            n_reused += 1
            embeddings[key] = record
            continue
        if encoder is None:
            encoder = model_instance()
        words = entry["text"].split()
        blocks = [" ".join(words[i : i + WORDS]) for i in range(0, len(words), WORDS)]
        vectors = np.array(list(encoder.embed(blocks, batch_size=12)), dtype=float)
        pooled = np.average(vectors, axis=0, weights=[len(b.split()) for b in blocks])
        vector = pooled / np.linalg.norm(pooled)
        embeddings[key] = dict(
            ticker=ticker,
            accession=entry["accession"],
            filing_date=entry["filing_date"],
            text_sha256=entry["text_sha256"],
            model=MODEL,
            model_revision=REVISION,
            words_per_chunk=WORDS,
            n_chunks=len(blocks),
            dim=len(vector),
            vector=vector.tolist(),
        )
    matrices = {}
    for day, filings in active.items():
        vectors = np.array(
            [embeddings[f"{t}:{filings[t]['accession']}"]["vector"] for t in tickers]
        )
        # Angular chord distance on normalized vectors, in the same [0,1] scale as price distance.
        distance = chord_distance(vectors)
        matrices[day] = dict(
            tickers=tickers,
            matrix=distance.tolist(),
            active_filings=filings,
            max_filing_date=max(e["filing_date"] for e in filings.values()),
            point_in_time_ok=True,
        )
    write_json(embeddings, path)
    write_json(matrices, out("semantic", "semantic_distances.json"))
    write_json(
        dict(
            embedding_model=MODEL,
            model_revision=REVISION,
            n_embeddings=len(needed),
            n_reused_vectors=n_reused,
            text_source=sources["source"],
            n_rebalance_dates=len(dates),
            dim=cfg["semantic"]["embed_dim"],
            all_point_in_time_ok=True,
            descriptions_sha256=sha256(directory / "descriptions.json"),
            embeddings_sha256=sha256(path),
            distance="sqrt((1-cosine)/2)",
            words_per_chunk=WORDS,
        ),
        out("semantic", "audit.json"),
    )
    log(
        "semantic_embed",
        f"{len(embeddings)} filing vectors, {len(matrices)} dated matrices",
    )


if __name__ == "__main__":
    main()
