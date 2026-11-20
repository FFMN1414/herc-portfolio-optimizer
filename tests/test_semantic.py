"""Phase 2 semantic-layer checks: blend identities, distance-matrix validation,
point-in-time picker, matrix properties, invalid inputs."""
import numpy as np
import pandas as pd
import pytest

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from herc import _corr_distance, blend_distance, herc_weights  # noqa: E402


def _returns(n, t=800, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(rng.normal(0, 1, (t, n)), columns=[f"A{i}" for i in range(n)])


def test_blend_identity_endpoints():
    d_fin = np.array([[0.0, 0.5], [0.5, 0.0]])
    d_sem = np.array([[0.0, 0.9], [0.9, 0.0]])
    assert np.allclose(blend_distance(d_fin, d_sem, 0.0), d_fin, atol=1e-15)
    assert np.allclose(blend_distance(d_fin, d_sem, 1.0), d_sem, atol=1e-15)
    assert np.allclose(blend_distance(d_fin, d_sem, 0.5), 0.5 * d_fin + 0.5 * d_sem)


def test_blend_rejects_invalid_lambda():
    d_fin = np.array([[0.0, 0.5], [0.5, 0.0]])
    d_sem = np.array([[0.0, 0.9], [0.9, 0.0]])
    with pytest.raises(ValueError, match="in \\[0,1\\]"):
        blend_distance(d_fin, d_sem, -0.1)
    with pytest.raises(ValueError, match="in \\[0,1\\]"):
        blend_distance(d_fin, d_sem, 1.1)


def test_herc_with_correlation_distance_matches_default():
    df = _returns(5)
    d_fin = _corr_distance(df)
    w1, _ = herc_weights(df)
    w2, _ = herc_weights(df, dist_matrix=d_fin)
    assert np.allclose(w1, w2, atol=1e-12)


def test_herc_rejects_bad_distance_matrix():
    df = _returns(3)
    asym = np.array([[0.0, 0.1, 0.2], [0.3, 0.0, 0.1], [0.2, 0.1, 0.0]])
    with pytest.raises(ValueError, match="symmetric"):
        herc_weights(df, dist_matrix=asym)
    bad_diag = np.array([[1.0, 0.1], [0.1, 0.0]])
    with pytest.raises(ValueError, match="diagonal"):
        herc_weights(_returns(2), dist_matrix=bad_diag)
    out_of_range = np.array([[0.0, 1.5], [1.5, 0.0]])
    with pytest.raises(ValueError, match=r"\[0,1\]"):
        herc_weights(_returns(2), dist_matrix=out_of_range)


def test_semantic_distance_properties():
    from semantic_embed import chord_distance

    vecs = np.array([[1., 0.], [0., 1.], [-1., 0.]])
    np.testing.assert_allclose(chord_distance(vecs), [
        [0, np.sqrt(0.5), 1], [np.sqrt(0.5), 0, np.sqrt(0.5)], [1, np.sqrt(0.5), 0]
    ])
