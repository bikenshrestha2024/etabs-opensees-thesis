"""Read-only native tab for the fitted M6 pilot."""

import hashlib
import json
import os

import pytest

from tools.kobe_recovery import m6_fitted_tab as tab


@pytest.fixture
def pilot(tmp_path):
    d = tmp_path / "Primary" / "XY"
    d.mkdir(parents=True)
    law = "FITTED_WALL_RESEARCH"
    trial = json.dumps(
        {
            "scope": "M6",
            "trial_type": law,
            "assignment": "a" * 64,
            "dt_s": 0.01,
            "algorithm": "ModifiedNewton",
            "test": "NormDispAndUnbalance",
            "tolerance": 1e-8,
            "mixed_rhs_limit": 0.01,
            "coupons": [
                {
                    "axis": 0,
                    "args_kPa": [33541020, 0.2, 2315.25, 42615.1, 0.6, 0.5, 2, 1.221],
                    "target_mpa": 45.0,
                    "peak_mpa": 45.0,
                    "peak_strain": 0.002683,
                }
            ]
            * 16,
        }
    ).encode()
    (d / "Trial.json").write_bytes(trial)
    data = {
        "status": "DYNAMIC",
        "accepted_s": 1.0,
        "elapsed_dynamic_s": 500.0,
        "failed_attempts": 5,
        "layout": "M6",
        "orientation": "XY",
        "target_s": 40.94,
        "full_record": False,
        "scope": {
            "layout": "M6",
            "orientation": "XY",
            "wall_control": law,
            "wall_card_sha256": "a" * 64,
            "fitted_trial_sha256": hashlib.sha256(trial).hexdigest(),
            "motion": {"event": "Kobe", "runtime_duration_s": 40.94},
            "physical_supports": list(range(32)),
            "active_fvd_tags": list(range(40)),
            "header_attachment": "SHARED_NODES",
        },
        "building": {
            "time_s": 1.0,
            "roof_X_m": -0.05,
            "roof_Y_m": 0.25,
            "max_drift_X": 0.003,
            "max_drift_Y": 0.002,
            "base_Fx_kN": 50,
            "base_Fy_kN": -20,
        },
        "gauge": {
            "ASSEMBLED_EQUILIBRIUM/0/max_force_kN": 0.001,
            "ASSEMBLED_EQUILIBRIUM/0/max_moment_kNm": 0.002,
        },
    }
    (d / "Progress.json").write_text(json.dumps(data))
    os.utime(d / "Progress.json", (100, 100))
    (d / "Storey_Centre_History.csv").write_text(
        "time_s,storey,drift_X,drift_Y\n"
        + "0.5,1,1,2\n" * 4000
        + "".join(
            f"1.,{i},{-0.003 if i == 13 else 0},{0.002 if i == 22 else 0}\n"
            for i in range(1, 26)
        )
        + "1.01,1,.45,.45\n"
    )
    return d, data


def read(d):
    return tab.snapshot(d.parents[1], "XY", now=110)


def test_signed_at_accepted_clock_only(pilot):
    d, _ = pilot
    p = read(d)
    assert p["status"] == "DYNAMIC"
    assert (
        p["time_s"] == 1
        and p["cost"] == 5
        and p["age_s"] == 10
        and p["elapsed_s"] == 500
    )
    assert p["force_kN"] == 0.001 and p["moment_kNm"] == 0.002 and p["retries"] == 5
    assert p["base_kN"] == [50, -20] and p["roof_mm"] == [-50, 250]
    assert p["drift_pct"] == pytest.approx([-0.3, 0.2]) and p["storeys"] == [13, 22]
    assert p["coupon"]["peak_mpa"] == 45.0
    assert tab.snapshot(d.parents[1], "YX") == {"status": "Pending"}
    assert tab.snapshot(d.parents[1], "XY", variant="Half") == {"status": "Pending"}
    assert tab.WEEK_COST == pytest.approx(7.03468, rel=1e-4)


@pytest.mark.parametrize("bad", ["time", "count", "signed", "torn", "malformed"])
def test_withhold_drift_on_mismatched_or_partial_floor_rows(pilot, bad):
    d, _ = pilot
    f = d / "Storey_Centre_History.csv"
    f.write_text(
        f.read_text().replace(
            "1.,25,0,0\n",
            {
                "time": ".99,25,0,0\n",
                "count": "1.,1,0,0\n",
                "signed": "1.,25,-.1,0\n",
                "torn": "",
                "malformed": "1.,25,nan,0\n",
            }[bad],
        )
    )
    p = read(d)
    assert (
        p["roof_mm"] == [-50, 250]
        and p["drift_pct"] == [None, None]
        and p["storeys"] == [None, None]
    )


def test_missing_bad_or_old_receipts(pilot):
    d, p = pilot
    f = d / "Progress.json"
    for status in ("ASSEMBLY", "GRAVITY", "FAILED", "INTERRUPTED"):
        f.write_text(
            json.dumps({"status": status, "layout": "M6", "orientation": "XY"})
        )
        assert read(d)["status"] == status and "roof_mm" not in read(d)
    for raw in (
        "{",
        "null",
        json.dumps(dict(p, orientation="YX")),
        json.dumps(dict(p, status="FULL SOLVER COMPLETE")),
        json.dumps(dict(p, building=dict(p["building"], time_s=0.99))),
        json.dumps(dict(p, gauge={})),
        json.dumps(dict(p, elapsed_dynamic_s=float("nan"))),
    ):
        f.write_text(raw)
        assert read(d) == {"status": "Check receipt"}
    f.write_text(json.dumps(p))
    (d / "Trial.json").write_bytes((d / "Trial.json").read_bytes() + b" ")
    assert read(d) == {"status": "Check receipt"}


def test_stop_and_refinement_do_not_reuse_old_rows(pilot):
    d, p = pilot
    path = d / "Progress.json"
    assert tab._display(read(d))[0][0] == "DYNAMIC"
    assert (
        tab._display(tab.snapshot(d.parents[1], "XY", now=191))[0][0]
        == "No fresh update"
    )
    p.update(status=tab.FINISH, accepted_s=tab.TARGET, full_record=True)
    p["building"]["time_s"] = tab.TARGET
    path.write_text(json.dumps(p))
    clocks, response = tab._display(read(d))
    assert clocks[:3] == ("Solver complete", "40.940000", "0:08:20")
    assert response[2:4] == ("\u2014", "\u2014")
    half = d.parents[1] / "Half" / "XY"
    half.parent.mkdir()
    d.rename(half)
    assert tab.snapshot(half.parents[1], "XY", variant="Half") == {
        "status": "Check receipt"
    }
    trial = json.loads((half / "Trial.json").read_bytes())
    trial.update(dt_s=0.005, algorithm="Newton", mixed_rhs_limit=0.001)
    raw = json.dumps(trial).encode()
    (half / "Trial.json").write_bytes(raw)
    p["scope"]["fitted_trial_sha256"] = hashlib.sha256(raw).hexdigest()
    (half / "Progress.json").write_text(json.dumps(p))
    assert tab.snapshot(half.parents[1], "XY", variant="Half")["time_s"] == tab.TARGET
    assert tab.snapshot(half.parents[1], "XY") == {"status": "Pending"}


@pytest.mark.parametrize("cube_first", [False, True])
def test_tab_refresh_without_solver_or_window(pilot, monkeypatch, cube_first):
    from unittest.mock import MagicMock, call

    ttk = pytest.importorskip("tkinter.ttk")

    d, p = pilot
    if cube_first:
        cube = write_cube(d, p, "Cube")
        (cube / "Storey_Centre_History.csv").write_bytes(
            (d / "Storey_Centre_History.csv").read_bytes()
        )
        d = cube
    frames = [MagicMock(), MagicMock()]
    progress, response, selector = MagicMock(), MagicMock(), MagicMock()
    selector.current.return_value = 0
    monkeypatch.setattr(ttk, "Frame", MagicMock(side_effect=frames))
    monkeypatch.setattr(ttk, "Treeview", MagicMock(side_effect=[progress, response]))
    monkeypatch.setattr(ttk, "Combobox", MagicMock(return_value=selector))
    monkeypatch.setattr(ttk, "Label", MagicMock())
    tabs = MagicMock()
    body = tab.fitted_tab(tabs, d.parents[1])
    tabs.add.assert_called_once()
    modes = ttk.Combobox.call_args.kwargs["values"]
    assert (
        len(modes) == 4 and modes[0] == tab.LABELS["Cube" if cube_first else "Primary"]
    )
    assert body.after.call_args.args[0] == 5000
    xy = response.item.call_args_list[0].kwargs["values"]
    assert xy[:3] == ("XY", "-50.000", "+250.000") and "L13" in xy[3]
    selector.current.return_value = 1
    selector.bind.call_args.args[1]()
    pending = ("\u2014",) * 6
    assert response.item.call_args_list[-2:] == [
        call(a, values=(a, *pending)) for a in ("XY", "YX")
    ]
    selector.current.return_value = 0
    (d / "Progress.json").write_text("{")
    body.after.call_args.args[1]()
    assert progress.item.call_args_list[-2].kwargs["values"][1] == "Check receipt"
    assert response.item.call_args_list[-2].kwargs["values"] == ("XY", *pending)
    assert body.after.call_count == 2


def write_cube(d, p, variant):
    root = d.parents[1]
    cube = root / variant / "XY"
    cube.mkdir(parents=True)
    trial = json.loads((d / "Trial.json").read_bytes())
    trial["cylinder_factor"] = 0.8
    trial["wall_concrete"] = {
        "fpcc": -36.0,
        "epcc": -0.002,
        "Ec": 33541.02,
        "ft": 3.27081706709785,
        "et": 9.7516923072e-5,
    }
    web = trial["coupons"][0]
    web.update(
        target_mpa=36.0, target_strain=0.002, peak_mpa=35.999999999, peak_strain=0.002
    )
    web["args_kPa"] = [
        33541020,
        0.2,
        3270.817067,
        34531.094477,
        0.6,
        0.5,
        2.0,
        1.253068884,
    ]
    trial["dt_s"] = 0.005 if variant == "CubeHalf" else 0.01
    raw = json.dumps(trial).encode()
    p["scope"]["fitted_trial_sha256"] = hashlib.sha256(raw).hexdigest()
    (cube / "Trial.json").write_bytes(raw)
    (cube / "Progress.json").write_text(json.dumps(p))
    return cube


def test_cube_modes_and_legacy_stop(pilot):
    d, p = pilot
    root = d.parents[1]
    assert tab._variants(root)[0] == "Primary"
    (root / "SensitivityStopped.json").write_text("{}")
    assert read(d)["status"] == "Partial"
    assert read(d)["time_s"] == 1
    write_cube(d, p, "Cube")
    assert tab._variants(root) == ("Cube", "CubeHalf", "Primary", "Half")
    assert read(d)["status"] == "DYNAMIC" and read(d)["coupon"]["target_mpa"] == 36.0
    assert tab.snapshot(root, "XY", variant="Primary")["status"] == "Partial"
    assert tab.snapshot(root, "XY", variant="CubeHalf") == {"status": "Pending"}
    write_cube(d, p, "CubeHalf")
    assert (
        tab.snapshot(root, "XY", variant="CubeHalf")["coupon"]["peak_strain"] == 0.002
    )
    assert tab.snapshot(root, "YX") == {"status": "Pending"}


@pytest.mark.parametrize("bad", ["factor", "fc", "eps", "dt", "args", "target"])
def test_reject_wrong_cube_evidence(pilot, bad):
    d, p = pilot
    cube = write_cube(d, p, "Cube")
    trial = json.loads((cube / "Trial.json").read_bytes())
    if bad == "factor":
        trial.pop("cylinder_factor")
    elif bad == "fc":
        trial["wall_concrete"]["fpcc"] = -45.0
    elif bad == "eps":
        trial["wall_concrete"]["epcc"] = -0.002683
    elif bad == "dt":
        trial["dt_s"] = 0.005
    elif bad == "args":
        trial["coupons"][0]["args_kPa"][2] = 2315.25
    else:
        trial["coupons"][0]["target_mpa"] = 45.0
    raw = json.dumps(trial).encode()
    p["scope"]["fitted_trial_sha256"] = hashlib.sha256(raw).hexdigest()
    (cube / "Trial.json").write_bytes(raw)
    (cube / "Progress.json").write_text(json.dumps(p))
    assert read(d) == {"status": "Check receipt"}


def test_frozen_receipt_preserves_response(pilot):
    d = pilot[0]
    path = d / "Progress.json"
    marker = d / "Stopped.json"
    marker.write_text(
        json.dumps({"progress_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    )
    p = read(d)
    assert p["status"] == "Stopped · partial" and p["roof_mm"] == [-50, 250]
    path.write_text(path.read_text() + " ")
    assert read(d) == {"status": "Check receipt"}
