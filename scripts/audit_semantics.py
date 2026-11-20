"""Check filing identity, distances and HERC weights using an independent tree implementation."""

import hashlib

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering

from audit_io import DATA, OUT, audit, load


def reference_herc(r, distance):
    n = r.shape[1]
    k = int(np.ceil(np.sqrt(n)))
    fit = AgglomerativeClustering(
        n_clusters=k, metric="precomputed", linkage="average", compute_full_tree=True
    ).fit(distance)
    leaves = {i: {i} for i in range(n)}
    for j, (left, right) in enumerate(fit.children_, start=n):
        leaves[j] = leaves[left] | leaves[right]
    groups = [
        set(np.flatnonzero(fit.labels_ == label)) for label in np.unique(fit.labels_)
    ]
    risk, internal = [], []
    for cluster in groups:
        ids = sorted(cluster)
        part = r[:, ids]
        inverse = 1 / part.std(axis=0, ddof=1)
        mix = inverse / inverse.sum()
        risk.append((part @ mix).std(ddof=1))
        internal.append(mix)
    w = np.zeros(n)
    for j, group in enumerate(groups):
        budget = 1.0
        for left, right in fit.children_[n - k :]:
            lhs, rhs = leaves[left], leaves[right]
            if not group.issubset(lhs | rhs):
                continue
            rl = sum(ri for g, ri in zip(groups, risk) if g.issubset(lhs))
            rr = sum(ri for g, ri in zip(groups, risk) if g.issubset(rhs))
            budget *= (rr if group.issubset(lhs) else rl) / (rl + rr)
        w[sorted(group)] = internal[j] * budget
    return w, groups


def check(cfg, record):
    tickers = sorted(cfg["universe"]["tickers"])
    prices = (
        pd.read_csv(DATA / "raw/prices.csv", index_col=0, parse_dates=True)
        .sort_index()
        .loc[cfg["data"]["start"] : cfg["data"]["end"], tickers]
    )
    returns = prices.div(prices.shift()).iloc[1:] - 1
    descriptions = load(DATA / "semantic/descriptions.json")
    sources = load(DATA / "semantic/sources.json")
    reference_path = DATA / "semantic/example_vectors.json"
    reference_vectors = {}
    if sources.get("example_vectors_sha256"):
        if hashlib.sha256(reference_path.read_bytes()).hexdigest() != sources["example_vectors_sha256"]:
            raise ValueError("Reference embedding file hash differs from source record")
        reference_vectors = load(reference_path)
    embeddings = load(OUT / "semantic/embeddings.json")
    matrices = load(OUT / "semantic/semantic_distances.json")
    weights_b = pd.read_csv(OUT / "weights/weights_B.csv", index_col=0)
    weights_c = {
        float(v): pd.read_csv(
            OUT / "weights" / f"weights_C_lambda{float(v)}.csv", index_col=0
        )
        for v in cfg["semantic"]["blend_lambda_grid"]
    }
    meta_b = load(OUT / "cvar/herc_meta_B.json")
    meta_c = {
        lam: load(OUT / "cvar" / f"herc_meta_C_lambda{lam}.json") for lam in weights_c
    }
    if list(weights_b.index) != list(matrices) or list(weights_b) != tickers:
        raise ValueError("Dates or symbols differ across model and distance outputs")
    for day, entry in matrices.items():
        if entry["tickers"] != tickers or day not in sources["valid_trade_dates"]:
            raise ValueError(f"{day}: source coverage or ticker order mismatch")
        vec = []
        for t in tickers:
            active = entry["active_filings"][t]
            candidates = [e for e in descriptions[t] if e["filing_date"] < day]
            selected = max(candidates, key=lambda e: (e["filing_date"], e["accession"]))
            digest = hashlib.sha256(selected["text"].encode()).hexdigest()
            key = t + ":" + selected["accession"]
            emb = embeddings[key]
            if (
                active["accession"] != selected["accession"]
                or active["filing_date"] != selected["filing_date"]
                or any(x["text_sha256"] != digest for x in (active, selected, emb))
                or len(selected["text"].split()) < 160
            ):
                raise ValueError(
                    f"{day} {t}: filing selection, hash or length mismatch"
                )
            vector = np.asarray(emb["vector"], dtype=float)
            if (emb["model"] != cfg["semantic"]["embed_model"]
                or vector.shape != (cfg["semantic"]["embed_dim"],)
                or not np.isfinite(vector).all()
                or abs(np.linalg.norm(vector) - 1) > 1e-6):
                raise ValueError(f"{key}: invalid encoder identity, shape or normalization")
            if reference_vectors.get(key, {}).get("text_sha256") == digest:
                record(f"{day}_{t}_reference_vector",
                       np.max(np.abs(vector - reference_vectors[key]["vector"])), 1e-10)
            vec.append(vector)
        V = np.asarray(vec)
        V = V / np.linalg.norm(V, axis=1, keepdims=True)
        # Chord distance directly from normalized vectors; independent of the cosine formula.
        ref = np.linalg.norm(V[:, None, :] - V[None, :, :], axis=2) / 2
        record(
            day + "_semantic_distance",
            np.max(abs(ref - np.array(entry["matrix"]))),
            1e-8,
        )
        window = returns[returns.index < pd.Timestamp(day)].tail(
            int(cfg["split"]["train_window_years"] * 252)
        )
        b = meta_b[day]
        if (
            b["window_end"] != str(window.index[-1].date())
            or b["window_start"] != str(window.index[0].date())
            or len(window) != b["n_obs"]
        ):
            raise ValueError(f"{day}: wrong training window")
        rho = np.corrcoef(window.to_numpy().T)
        fin = np.sqrt(np.maximum(0, (1 - rho) / 2))
        np.fill_diagonal(fin, 0)
        record(
            day + "_price_distance",
            np.max(abs(fin - np.array(b["financial_distance"]))),
            1e-8,
        )
        for name, lam, w, meta in [("B", 0.0, weights_b, b)] + [
            (f"C_{x}", x, frame, meta_c[x][day]) for x, frame in weights_c.items()
        ]:
            blended = (1 - lam) * fin + lam * ref
            expected, groups = reference_herc(window.to_numpy(), blended)
            record(
                f"{day}_{name}_allocation",
                np.max(abs(expected - w.loc[day].to_numpy())),
                1e-8,
            )
            record(
                f"{day}_{name}_cluster_membership",
                float(
                    {frozenset(g) for g in groups}
                    != {frozenset(g) for g in meta["clusters"]}
                ),
                0.0,
            )
            if name != "B":
                record(
                    f"{day}_{name}_blended_distance",
                    np.max(abs(blended - np.asarray(meta["distance"]))),
                    1e-8,
                )
    record(
        "zero_blend_equals_price_weights",
        np.abs(weights_b - weights_c[0.0]).to_numpy().max(),
        1e-12,
    )
    check_sensitivities(cfg, record)


def check_sensitivities(cfg, record):
    sens = load(OUT / "metrics/sensitivity_lambda.json")["sensitivity_lambda"]
    if [row["lambda"] for row in sens] != cfg["semantic"]["blend_lambda_grid"]:
        raise ValueError("Lambda sensitivity rows must match the complete configured grid in order")
    for row in sens:
        metrics = load(
            OUT / "metrics" / f"metrics_C_lambda{float(row['lambda'])}.json"
        )["gross_metrics"]
        record(
            f"sensitivity_lambda_{row['lambda']}",
            max(abs(v - row[k]) for k, v in metrics.items() if v is not None),
            1e-10,
        )
    rows = load(OUT / "metrics/sensitivity_alpha.json")["sensitivity_alpha_modelD"]
    if [v["alpha"] for v in rows] != cfg["cvar_opt"]["alpha_grid"] or any(
        v["evaluation_alpha"] != cfg["metrics"]["cvar_alpha"] for v in rows
    ):
        raise ValueError(
            "Sensitivity comparison must use the configured common evaluation confidence"
        )
    main = [row for row in rows if row["alpha"] == cfg["metrics"]["cvar_alpha"]]
    if len(main) != 1:
        raise ValueError("Expected exactly one sensitivity row at the main confidence")
    model = load(OUT / "metrics/comparison.json")["comparison"]["D_semantic_cvar"]
    for mode, values in (("gross", main[0]), ("net", main[0]["net"])):
        residual = 0.0
        for key, expected in model[mode].items():
            actual = values[key]
            if expected is None:
                if actual is not None:
                    raise ValueError(f"{mode} {key}: expected an undefined metric")
            else:
                if not np.isfinite([actual, expected]).all():
                    raise ValueError(f"{mode} {key}: nonfinite sensitivity metric")
                residual = max(residual, abs(actual - expected))
        name = "main_solver_sensitivity_identity" + ("_net" if mode == "net" else "")
        record(name, residual, 1e-8)


if __name__ == "__main__":
    raise SystemExit(audit(check, "verification_report2.json"))
