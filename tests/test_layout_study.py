"""Analytical invariants, output wiring and tamper checks for the offline study."""

import csv
import json
from types import SimpleNamespace

import numpy as np
import pytest

from tools.kobe_recovery import layout_kernel as kernel
from tools.kobe_recovery import layout_report as report
from tools.kobe_recovery import layout_screen as screen
from tools.kobe_recovery import layout_sizing as sizing


def test_constant_input_undamped_oscillator():
    dt = 0.01
    t = np.arange(201) * dt
    a = np.column_stack([np.ones(len(t)), np.zeros(len(t))])
    w = np.array([3.0])
    gamma = np.array([[2.0, 0.0]])
    zero = np.empty(0)
    hist, *_, ext, visc, error, ref = kernel.integrate(
        a, dt, 4, w, gamma, np.empty((0, 1)), zero, zero, 0.0
    )
    assert hist[:, 0] == pytest.approx(2 * (np.cos(3 * t) - 1) / 9, abs=1e-10)
    assert hist[:, 1] == pytest.approx(-2 * np.sin(3 * t) / 3, abs=2e-10)
    assert visc == 0 and ext > 0 and error / ref < 1e-9


def test_nonlinear_devices_keep_sign_and_work():
    t = np.arange(251) * 0.01
    ag = np.column_stack((np.sin(4 * t), np.cos(3 * t)))

    def solve(sign):
        return kernel.integrate(
            sign * ag,
            0.01,
            8,
            np.array([2.0]),
            np.array([[1.0, 2.0]]),
            np.ones((1, 1)),
            np.array([120.0]),
            np.array([3.0]),
        )

    h, f, p, v, e, ext, damp, err, ref = solve(1)
    h2, *_ = solve(-1)
    np.testing.assert_allclose(h, -h2, atol=1e-11)
    assert f[0] >= abs(h[:, 2]).max() and p[0] >= abs(h[:, 0] - h[:, 2] / 120).max()
    assert v[0] == pytest.approx((f[0] / 3) ** 2.5)
    assert min(e[0], damp, ext) > 0 and err / ref < 1e-7


def test_mass_reaction_and_signed_drift():
    modes = {
        "periods": np.array([np.pi]),
        "gammas": np.array([[3.0, 0.0]]),
        "stories": np.array([[[0.25, 0.0, 0.0]], [[0.5, 0.0, 0.0]]]),
        "z_m": np.array([3.8, 7.6]),
        "axial": np.array([[0.5]]),
    }
    ag = np.array([[1.0, -1.0]])
    u, d, b, a = screen.response(modes, ag, np.array([[0.04, 0.0, 2.0]]))
    np.testing.assert_allclose(u[0, :, 0], [10.0, 20.0])
    np.testing.assert_allclose(38 * d.sum(axis=1), u[:, -1])
    np.testing.assert_allclose(b, [[-3 * 1.16, 0]])
    np.testing.assert_allclose(a, [[1 - (1.16 + 3) * 0.5, -1]])


def test_screen_uses_fastest_lower_coefficient_piston():
    rows = [
        {
            "event": "Kobe",
            "assignment": "XY",
            "tag": 104958,
            "scale": s,
            "force_kN": 2600 * s,
            "speed_m_s": 0.18 if s == 0.85 else 0.02,
            "piston_mm": 115.0,
        }
        for s in screen.SCALES
    ]
    r = sizing.envelope(rows, 5471)
    assert r["actual_kN"] < 3000 < r["screen_kN"] and not r["within"]
    assert r["stroke_mm"] == 125.0
    assert r["force_case"].endswith("0.85")
    with pytest.raises(ValueError, match="Missing"):
        sizing.envelope(rows[:-1], 5471)


def test_checkpoint_requires_full_grid_and_uses_column_names(tmp_path):
    path = tmp_path / "Response.csv"
    for i in (0, 1):
        with path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time_s", "aux", "roof_ax_m_s2", *reversed(report.CHANNELS)])
            for k in range(346 - i):
                w.writerow([k * 0.01, 12, 15, *reversed(range(8))])
                if k == 125:
                    w.writerow([1.255, 14, 0, *([1.0] * 8)])
        if i:
            with pytest.raises(ValueError, match="Missing"):
                report.shared_grid(path)
        else:
            z = report.shared_grid(path)
            assert z.shape == (346, 8)
            np.testing.assert_array_equal(z[-1], np.arange(8))


def test_case_checkpoint_refuses_changed_files(tmp_path):
    ident = {"event": "Kobe", "layout": "M0"}
    names = (
        "History.npz",
        "Openings.csv",
        "Response.csv",
        "Storeys.csv",
        "Peaks.csv",
        "Floors.csv",
    )
    for name in names:
        (tmp_path / name).write_text(name)
    saved = {
        "identity": ident,
        "artifacts": {k: screen.sha(tmp_path / k) for k in names},
    }
    (tmp_path / "Complete.json").write_text(json.dumps(saved))
    assert screen.validate(tmp_path, ident) == saved
    with pytest.raises(ValueError, match="Different"):
        screen.validate(tmp_path, dict(ident, layout="M1"))
    (tmp_path / "Response.csv").write_text("changed")
    with pytest.raises(ValueError, match="Output"):
        screen.validate(tmp_path, ident)


def test_matching_case_name_and_coefficients():
    m = SimpleNamespace(event="Hector Mine", orientation="YX")
    assert screen.case_id("M2", m) == "M2_Hector-Mine_YX"
    links = [{"parameters": {"Cd": v}} for v in (5471, 6283)]
    assert screen.configuration(links, "source").tolist() == [5471, 6283]
    assert screen.configuration(links, 1.0).tolist() == [5471, 5471]


def test_100_unique_openings_and_gravity_proxy(tmp_path):
    f = tmp_path / "Materials.json"
    rows = [
        {"object": str(i), "vn_kN": 50, "story": 10, "bay": "A"} for i in range(100)
    ]
    f.write_text(json.dumps({"tables": {"Openings": rows}}))
    for ax in ("XY", "YX"):
        path = tmp_path / f"Runs/M6_Kobe_{ax}"
        path.mkdir(parents=True)
        screen.csv_table(
            path / "Openings.csv",
            [{"opening": i, "signed_peak_kN": -i, "time_s": 0.1} for i in range(100)],
        )
    data = report.opening_audit(tmp_path, tmp_path)
    assert len(data) == 200 and data[0]["ratio"] == 1.98
    rows[-1] = rows[0]
    f.write_text(json.dumps({"tables": {"Openings": rows}}))
    with pytest.raises(ValueError, match="definitions"):
        report.opening_audit(tmp_path, tmp_path)


def test_prescribed_modal_damping_and_signed_acceleration(monkeypatch):
    # Match the batch boundary. DLLs loaded by earlier Windows native tests
    # can otherwise abort SciPy's dense-output dot product in this process.
    import multiprocessing

    monkeypatch.setenv("MKL_THREADING_LAYER", "SEQUENTIAL")
    worker = multiprocessing.get_context("spawn").Process(target=_damping_reference)
    worker.start()
    worker.join(timeout=50)
    if worker.is_alive():
        worker.terminate()
        worker.join()
        pytest.fail("Damping check timed out")
    assert worker.exitcode == 0


def _damping_reference():
    from tools.kobe_recovery.layout_damping import project

    md = {
        "periods": np.array([np.pi]),
        "gammas": np.array([[1.0, 0.0]]),
        "stories": np.ones((25, 1, 3)),
        "z_m": 3.8 * np.arange(1, 26),
        "axial": np.empty((0, 1)),
    }
    ag = np.zeros((11, 2))
    ag[:, 0] = 1.0
    values = project(md, ag, np.zeros(1))
    theory = (np.cos(2 * np.arange(11) * 0.01) - 1) / 4.0
    np.testing.assert_allclose(values[:, 0], theory * 1000, atol=1e-9)
    np.testing.assert_allclose(values[:, 2], -4 * theory, atol=1e-10)


def test_local_opening_cut_keeps_only_matching_evidence():
    from tools.kobe_recovery.layout_mesh_view import refinement

    items = [
        {
            "slab": "True",
            "conforming_arms": "True",
            "division": n,
            "panels": 128 * n**2,
            "model_sha256": "same",
            "demand_sha256": "common",
            "elapsed_s": 0.05 * n,
            "hinge_shear_kN": 8 + n,
            "base_shear_kN": 3.0,
            "chord_mrad": 0.1,
        }
        for n in (8, 4, 2, 1)
    ]
    assert refinement(items, "same")[2]["hinge_shear_kN_delta"] == pytest.approx(25)
    items[1]["demand_sha256"] = "updated"
    with pytest.raises(ValueError, match="Mismatched"):
        refinement(items, "same")


def test_replay_needs_bound_history(tmp_path):
    d = tmp_path / "Replay/M2"
    d.mkdir(parents=True)
    p = d / "Links.csv"
    p.write_text("demo")
    trial = {
        "schema": 1,
        "layout": "M2",
        "event": "Kobe",
        "links": 20,
        "Cd": 5471.0,
        "alpha": 0.4,
        "K": screen.K,
        "links_sha256": screen.sha(p),
        "cases": {},
    }
    for a in ("XY", "YX"):
        case = tmp_path / f"Runs/M2_Kobe_{a}"
        case.mkdir(parents=True)
        run = case / "Complete.json"
        run.write_text(json.dumps({"identity": a}))
        trial["cases"][a] = {
            "receipt_sha256": screen.sha(run),
            "identity": a,
            "fine": {"max_force_history_error_pct": 0.01},
        }
    (d / "Summary.json").write_text(json.dumps(trial))
    assert report.replay_summary(tmp_path) == {"M2": 0.01}
    run.write_text("changed")
    with pytest.raises(ValueError, match="input changed"):
        report.replay_summary(tmp_path)
