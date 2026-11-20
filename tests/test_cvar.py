"""Known-value checks for CVaR metrics and the anchored CVaR optimizer."""
import numpy as np
import pandas as pd
import pytest

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from metrics import cvar_loss  # noqa: E402
from cvar_opt import cvar_problem  # noqa: E402


def test_cvar_hand_computable_case():
    # 5 returns; alpha=0.95 -> tail of ceil(0.05*5)=1 worst day -> CVaR = 0.05
    r = [-0.05, -0.03, -0.01, 0.02, 0.04]
    assert cvar_loss(r, 0.95) == pytest.approx(0.05, abs=1e-12)
    # alpha=0.80 -> tail of ceil(0.20*5)=1 -> still 0.05
    assert cvar_loss(r, 0.80) == pytest.approx(0.05, abs=1e-12)


def test_cvar_alpha_out_of_range_raises():
    r = [0.01, -0.02]
    with pytest.raises(ValueError):
        cvar_loss(r, 1.5)
    with pytest.raises(ValueError):
        cvar_loss(r, 0.0)


def test_cvar_empty_raises():
    with pytest.raises(ValueError):
        cvar_loss([])


def test_cvar_problem_solution_matches_empirical():
    rng = np.random.default_rng(0)
    R = rng.normal(0.0, 0.01, size=(63, 3))
    w_anchor = np.array([0.4, 0.3, 0.3])
    sol = cvar_problem(R, w_anchor, alpha=0.95, penalty=0.5, solver="CLARABEL")
    assert sol["is_optimal"]
    w = sol["w"]
    assert abs(w.sum() - 1.0) < 1e-6
    assert (w >= -1e-9).all()
    # LP-form CVaR of the solution must equal the order-statistic CVaR on the same scenarios
    empirical = cvar_loss(R @ w, 0.95)
    assert abs(sol["cvar_lp"] - empirical) < 1e-6


def test_primal_without_dual_is_flagged(monkeypatch):
    import cvxpy as cp

    solve = cp.Problem.solve

    def solve_without_dual(problem, **kwargs):
        value = solve(problem, **kwargs)
        problem.constraints[0].dual_variables[0].save_value(None)
        return value

    monkeypatch.setattr(cp.Problem, "solve", solve_without_dual)
    scenarios = np.array([[0.01, -0.01], [-0.02, 0.03], [0.04, -0.01]])
    sol = cvar_problem(scenarios, np.array([0.5, 0.5]))
    assert sol["w"] is not None
    assert sol["dual_tail"] is None
    assert not sol["is_optimal"]


def test_missing_solver_statistics(monkeypatch):
    import cvxpy as cp

    solve = cp.Problem.solve

    def without_stats(problem, **kwargs):
        value = solve(problem, **kwargs)
        problem._solver_stats = None
        return value

    monkeypatch.setattr(cp.Problem, "solve", without_stats)
    scenarios = np.array([[0.01, -0.02], [-0.03, 0.02], [0.04, 0.01]])
    sol = cvar_problem(scenarios, np.array([0.5, 0.5]))
    assert sol["is_optimal"] and sol["iterations"] is None
