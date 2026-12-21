"""Reversal checks retain concurrent values and distinguish stress refreshes."""

import csv

import pytest

from tools.kobe_recovery import refined_inverted as ri


def test_signed_reversal_uses_concurrent_force_and_slip():
    a = {1: {"h462_kN": 10, "h462_mm": 2}, 2: {"h462_kN": -9, "h462_mm": 4}}
    b = {1: {"h462_kN": 10, "h462_mm": 3}, 2: {"h462_kN": 9, "h462_mm": 1}}
    result = ri.difference(a, b, [1, 2], "h462")
    assert result["absolute_kN"] == 18
    assert result["delta_mm"] == -3
    assert result["fine_kN"] == 9
    assert result["coarse_kN"] == -9


def test_different_base_motion_refused():
    a = {0: {"dx_mm": 0, "dy_mm": 0, "drift_pct": 0.32}}
    b = {0: {"dx_mm": 0, "dy_mm": 1, "drift_pct": 0.32}}
    with pytest.raises(ValueError, match="motion"):
        ri.clocks(a, b, 1)


def test_sparse_stress_events_are_reconciled(tmp_path):
    def write(name, rows):
        with (tmp_path / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0])
            w.writeheader()
            w.writerows(rows)

    event = {
        "time_s": 1,
        "node": 1204,
        "max_stress_change_kPa": 1e-11,
        "max_strain_change": 0,
        "stress_kPa_before": 0,
        "stress_kPa_after": -1e-11,
    }
    write(
        "Wall_Scan.csv",
        [{"time_s": 1, "affected_nodes": 2, "max_stress_change_kPa": 1e-11}],
    )
    write("Wall_Scan_Nodes.csv", [event, dict(event, node=1208)])
    assert ri.events(tmp_path) == [1204, 1208]
    for invalid in [[event], [event, event], [event, dict(event, node=1208, time_s=2)]]:
        write("Wall_Scan_Nodes.csv", invalid)
        with pytest.raises(ValueError):
            ri.events(tmp_path)


def test_signed_opening_work_at_reversal():
    rows = [
        {"h710_kN": force, "h710_mm": slip}
        for force, slip in ((0, 0), (250, 4), (0, 1))
    ]
    assert ri.opening_work(rows, 710) == pytest.approx(0.125)


def test_drift_filter_keeps_shared_boundary():
    a = {
        i: {"dx_mm": 0, "dy_mm": 0, "drift_pct": v}
        for i, v in enumerate((0.29, 0.30, 0.31))
    }
    assert ri.clocks(a, a, 3) == ([0, 1, 2], [1, 2])
    with pytest.raises(ValueError, match="stations"):
        ri.clocks(a, a, 4)


def test_joint_balance_preserves_signed_inertial_and_damping_terms():
    row = {"drift_pct": 0.31, "dx_mm": 1, "dy_mm": 0}
    for opening, centre in ri.CENTRES.items():
        row.update(
            {
                f"h{opening}_kN": 0,
                f"h{opening}_mm": 0,
                f"opening{opening}_right_Fz_kN": 0,
                f"n{centre}_az": 0,
                f"n{centre}_damping_kN": 0,
                f"h{opening}_error": 0,
            }
        )
    for tag in ri.LEGS:
        row.update({f"link{tag}_{unit}": 0 for unit in ("kN", "mm", "mps")})
    a = {i: row for i in range(361)}
    b = {
        **a,
        360: {
            **row,
            "h462_kN": -3,
            "opening462_right_Fz_kN": 2,
            "n16822_az": 1.5,
            "n16822_damping_kN": 2,
        },
    }
    masses = {"16822": 2, "17029": 2}
    result = ri.compare(a, b, 1, masses, {"K": 1})["higher"][462]
    assert result["fine_kN"] == -3 and result["inertia_kN"] == 3
    b[360]["h462_kN"] = 3
    with pytest.raises(ValueError, match="decomposition"):
        ri.compare(a, b, 1, masses, {"K": 1})


def test_common_and_archive_must_stay_separate(tmp_path):
    with pytest.raises(ValueError, match="mix"):
        ri.audit(tmp_path, common=True, beyond=True)


def test_common_page_does_not_label_it_as_archived():
    body = ri.render(
        {
            "device": {"Cd": 5200},
            "group": "Corrected",
            "stem": "Common_cut",
            "through_s": 7.0,
            "cases": {},
            "comparisons": {},
            "excluded": ["YX_32"],
        }
    )
    assert "5,200" in body and "6,200" not in body and "Common_cut.json" in body
    assert "0.30L" in body and "0.09L" not in body
    assert "YX_32" in body and "7.00 s" in body


def test_correct_label_cannot_hide_duplicate_live_factor():
    from tools.kobe_recovery.m6_joint_trial import GRAVITY_BASIS

    d = {
        "preload_basis": GRAVITY_BASIS,
        "preload_model": "m",
        "preload_module": "hash",
        "joint_module": "hash",
        "preload_total_kN": -100,
        "preload_apex_kN": -23.945349372,
    }
    row = {
        "n4860_" + k + "_kN": 0.0
        for k in ("beam", "slab", "inertia", "link", "damping", "error")
    }
    row["n4860_beam_kN"] = d["preload_apex_kN"]
    ri.preload(d, [row], "m", d["preload_apex_kN"])
    with pytest.raises(ValueError, match="preload"):
        ri.preload({}, [row], "m", d["preload_apex_kN"])
    row["n4860_beam_kN"] += 0.84
    with pytest.raises(ValueError, match="apex"):
        ri.preload(d, [row], "m", d["preload_apex_kN"])
