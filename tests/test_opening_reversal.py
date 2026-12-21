"""Regression tests for opening 462 and its local evidence viewer."""

import csv
import math
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tools.kobe_recovery import opening_reversal as study
from tools.kobe_recovery import reversal_review as v


def test_inertia_and_sign():
    # The difference between two histories can coexist with equilibrium in each.
    for force, end, az in [
        (-0.311337, 325.093579, 557.863797),
        (643.019428, 307.009427, -595.984528),
    ]:
        assert abs(study.centre_balance(force, end, -5.62333905, 0.57322518, az)) < 1e-5
    with pytest.raises(ValueError):
        study.centre_balance(0, 0, 0, 0, 0)
    with pytest.raises(ValueError):
        study.centre_balance(0, 0, 0, 1, float("nan"))


def test_no_changes_outside_control():
    saved = study.i.assemble, study.i.sample, study.sp.lh.build_lintel_beam_hinges
    with pytest.raises(RuntimeError), study.control({}, 0.9, "damped"):
        assert saved[0] is not study.i.assemble
        raise RuntimeError("interruption")
    assert saved == (
        study.i.assemble,
        study.i.sample,
        study.sp.lh.build_lintel_beam_hinges,
    )


@pytest.mark.parametrize(
    "method,part", [(["Newmark", 0.5, 0.25], 0.9), (["Newmark", 0.55, 0.275625], 0.7)]
)
def test_receipt_rejects_unmatched_settings(method, part):
    with pytest.raises(ValueError):
        v.check_control("Series90", method, part)


def test_peak_is_insufficient_and_work_uses_subdivisions():
    def row(f, u):
        return {**dict.fromkeys(v.COLUMNS, 0.0), v.FORCE: f, "h462_mm": u}

    a = {0: row(0, 0), 2: row(100, 2)}
    b = {0: row(0, 0), 1: row(100, 1), 2: row(-100, 2)}
    delta = v.differences(a, b)
    assert delta[:2] == [2, 200]
    assert delta[-2] == 0
    assert delta[-1] == pytest.approx(0.05)
    with pytest.raises(ValueError):
        v.differences(a, {0: b[0], 1: b[1]})


def test_history_rejects_change_and_bad_clocks(tmp_path):
    p = tmp_path / "data.csv"
    data = dict.fromkeys([*v.COLUMNS, "t", "n16822_az", "h462_error"], 0)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data))
        w.writeheader()
        w.writerow(data)
        w.writerow(dict(data, t=0.001, step_s=0.001))
    sha = v.digest(p)
    assert list(v.history(p, sha, False)) == [0, 1000000]
    with p.open("a") as f:
        f.write(p.read_text().splitlines()[-1] + "\n")
    for key in (sha, v.digest(p)):
        with pytest.raises(ValueError):
            v.history(p, key, False)


def test_bad_input_does_not_overwrite_review(tmp_path):
    page = tmp_path / "Reversal/Review.html"
    page.parent.mkdir()
    page.write_text("prior")
    with patch.object(v, "render", side_effect=ValueError), pytest.raises(ValueError):
        v.publish(tmp_path)
    assert page.read_text() == "prior"


@pytest.mark.skipif(
    not os.environ.get("M6_OPENING_PROOF"), reason="private M6 native histories"
)
def test_checked_evidence():
    root = Path(os.environ["M6_OPENING_PROOF"])
    html = v.render(root)
    assert "643.33 kN" in html and "+661.41 kN" in html
    assert "Replay rejected" in html and "Series90" in html and "Smooth90" in html
    for href in html.split('href="')[1:]:
        name = href.split('"')[0]
        if name.startswith("#"):
            assert f'id="{name[1:]}"' in html
        elif not name.startswith("https:"):
            assert (root / "Reversal" / name).is_file()


def test_wall_noise_does_not_relax_other_reviews(tmp_path):
    from tools.kobe_recovery.stress_review import checked_scans

    (tmp_path / "Wall_Scan.csv").write_text(
        "time_s,wall_panels,wall_nodes,vectors,max_stress_change_kPa,passed,max_strain_change,changed_vectors\n0,100,132,2800,1e-11,True,0,1\n"
    )
    (tmp_path / "Coupling_Scan.csv").write_text(
        "time_s,openings,elements,nodes,max_force_change_kN,max_moment_change_kNm,balanced,events,changed,max_slip_change_m,max_rotation_change_rad,max_displacement_change\n0,2,18,20,0,0,True,0,0,0,0,0\n"
    )
    with pytest.raises(ValueError):
        checked_scans(tmp_path, [0], False)
    assert checked_scans(tmp_path, [0], False, use_wall_limit=True) == (1e-11, 0.0, 0.0)
    path = tmp_path / "Wall_Scan.csv"
    path.write_text(path.read_text().replace("1e-11", "1e-6"))
    with pytest.raises(ValueError):
        checked_scans(tmp_path, [0], False, use_wall_limit=True)


def test_quarter_nanoseconds_do_not_drop_half_of_nested_grid():
    coarse = [v.nanoseconds(0.35 + i * 0.0000390625 + 1e-13) for i in range(1793)]
    fine = [v.nanoseconds(0.35 + i * 0.00001953125 - 1e-13) for i in range(3585)]
    assert coarse == fine[::2]
    assert coarse[0] == v.WINDOW and coarse[-1] == 420000000
    assert fine[1] - fine[0] == 19531.25


def test_high_drift_uses_only_paired_stations_at_or_above_target():
    def row(drift, force):
        return {
            "drift_pct": drift,
            v.FORCE: force,
            "h710_kN": force * 2,
            v.RIGHT: -force,
        }

    a = {0: row(0.2999, 700), 1: row(0.30, 2), 3: row(0.31, -5)}
    b = {0: row(0.2999, 0), 1: row(0.30, -1), 2: row(0.32, 500), 3: row(0.31, -1)}
    assert v.high_drift(a, b) == pytest.approx([2, 4, math.sqrt(12.5), 8, 4])
    b[1]["drift_pct"] = 0.31
    with pytest.raises(ValueError, match="Different prescribed drift"):
        v.high_drift(a, b)
