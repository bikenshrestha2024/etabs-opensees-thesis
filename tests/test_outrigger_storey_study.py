"""Sweep algebra against a direct solve, optimum ranking and damper evidence."""
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from components.model import outrigger_storey_sweep as sweep
from components.sections import fvd_replacement_review as review
from components.ui import studio_outrigger_study as tab


def _frame(n=6, braces=((0, 2), (1, 4), (3, 5)), modes=2):
    """Fixed-base spring chain in X with unit responses in the module's row order."""
    k = np.zeros((n, n))
    for i in range(n):
        k[i, i] += 900.0
        if i:
            k[i - 1, i - 1] += 900.0
            k[i, i - 1] = k[i - 1, i] = -900.0
    m = np.full(n, 2.0)
    b = np.zeros((n, len(braces)))
    for q, (i, j) in enumerate(braces):
        b[i, q], b[j, q] = -1, 1
    values, shape = np.linalg.eigh(k / 2.0)
    shape = shape / math.sqrt(2.0)
    floor = np.zeros((n, 3 * n))
    floor[np.arange(n), 3 * np.arange(n)] = 1
    rows = np.vstack([shape[:, :modes].T, np.linalg.solve(k, b).T, np.linalg.solve(k, floor).T])
    u = np.zeros((len(rows), n, 6))
    u[:, :, 0] = rows
    t = SimpleNamespace(n_modes=modes, braces=[None] * len(braces), values=values[:modes], stiffness=np.array([400.0, 250.0, 700.0]),
                        half_mass=np.array([0.1, 0.2, 0.15]), i=np.array([p[0] for p in braces]), j=np.array([p[1] for p in braces]),
                        stretch=rows @ b, u=u, mass=np.repeat(m[:, None], 6, 1), gram=(rows * m) @ rows.T, floor_mass=m.copy(),
                        floor_of=np.arange(n), masters=np.arange(n))
    return t, k, m, b


def test_low_rank_static_solution_matches_direct_solve():
    t, k, _, b = _frame()
    load = np.arange(1.0, 7.0)
    active = [0, 2]
    got = sweep.Layout(t, active).at_masters(sweep.Layout(t, active).static(load, np.array([5 + 3 * f for f in range(6)])))[:, 0]
    full = k + b[:, active] * t.stiffness[active] @ b[:, active].T
    np.testing.assert_allclose(got, np.linalg.solve(full, load), rtol=1e-10)


def test_ritz_modes_are_exact_when_the_basis_is_complete():
    t, k, m, b = _frame(modes=6)
    omega2, weights, rows = sweep.Layout(t, [0, 1, 2]).modes(4)
    mass = np.diag(m.copy())
    for q in range(3):
        for end in (t.i[q], t.j[q]):
            mass[end, end] += t.half_mass[q]
    chol = np.linalg.inv(np.linalg.cholesky(mass))
    exact = np.linalg.eigvalsh(chol @ (k + b * t.stiffness @ b.T) @ chol.T)
    np.testing.assert_allclose(omega2, exact[:4], rtol=1e-8)
    phi = weights @ t.u[rows][:, :, 0]
    np.testing.assert_allclose(phi @ mass @ phi.T, np.eye(4), atol=1e-8)


def test_carried_weight_without_stiffness_only_adds_mass():
    t, *_ = _frame()
    bare, carried = sweep.Layout(t, []), sweep.Layout(t, [], [1])
    assert len(carried.active) == 0
    assert carried.floor_mass.sum() == pytest.approx(bare.floor_mass.sum() + 0.4)
    assert carried.modes(2)[0][0] < bare.modes(2)[0][0]


def _row(layout, storey, axis, drift, **extra):
    return dict(layout=layout, limit_state="ULS", method="MRSM", axis=axis, storey=storey, drift=drift, roof_mm=1e4 * drift, **extra)


def test_optimum_uses_the_worse_axis_and_the_damped_drift():
    rows = [_row("M0", 0, "X", .010), _row("M0", 0, "Y", .012)]
    for storey, x, y in ((11, .006, .0100), (13, .008, .0090)):
        rows += [_row("M2", storey, "X", x), _row("M2", storey, "Y", y * 2, damped_drift=y, reduction=.5)]
    best = {r["axis"]: r for r in sweep.optimum(rows)}
    assert best["X"]["storey"] == 11 and best["Y"]["storey"] == best["GOVERNING"]["storey"] == 13
    assert best["GOVERNING"]["drift"] == .0090
    assert best["GOVERNING"]["reduction_from_M0_percent"] == pytest.approx(25)


def test_beam_strength_and_joint_ratios():
    strength, area = review.bending_strength(6, 32, 500, 36)
    assert area == pytest.approx(4825.49, abs=.01)
    assert strength == pytest.approx(1644, rel=.01)
    screen = dict(layout="M2", peak_horizontal_kN=3000.0, peak_vertical_kN=600.0, missing=["cage"])
    row, = review.joint_rows(screen, dict(a=dict(bars_per_face=6, total_bars=12, diameter_mm=32, fy_MPa=500, fc_MPa=36)))
    assert row["moment_pinned_kNm"] == 900 and row["moment_fixed_kNm"] == 450
    assert row["pull_over_cage"] == pytest.approx(3000 / 4825.49, rel=1e-4)


def test_saving_keeps_the_engineers_decision(tmp_path):
    data = lambda: dict(storey=13, replacement=[], joints=[], joint_missing=[], ratings=[], leg=review.leg_check(2938),
                        decisions={q: dict(review.DECISION) for q in review.QUESTIONS})
    path = review.save(tmp_path, data())
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert all(not any(d.values()) for d in saved["decisions"].values())
    saved["decisions"][review.QUESTIONS[1]]["decision"] = "Add steel plate"
    path.write_text(json.dumps(saved), encoding="utf-8")
    review.save(tmp_path, data())
    assert json.loads(path.read_text(encoding="utf-8"))["decisions"][review.QUESTIONS[1]]["decision"] == "Add steel plate"
    assert "Add steel plate" in path.with_suffix(".md").read_text(encoding="utf-8")


def test_study_tab_finds_the_layouts_and_rejects_changed_models(tmp_path):
    from components.shared.file_hashing import sha256_file

    for name in ("M0", "M2"):
        (tmp_path / name).mkdir()
        (tmp_path / name / sweep.MODEL).write_text(name)
    case = SimpleNamespace(root=tmp_path / "M2")
    assert tab.layouts_folder(case, {}) == tmp_path
    with pytest.raises(ValueError, match="Link the M0"):
        tab.layouts_folder(SimpleNamespace(root=tmp_path / "Source"), {})
    study = dict(sources=dict(ULS=dict(M0=sha256_file(tmp_path / "M0" / sweep.MODEL), responses="x")))
    assert tab.current(study, tmp_path)
    (tmp_path / "M0" / sweep.MODEL).write_text("changed")
    assert not tab.current(study, tmp_path)
