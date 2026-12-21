"""Selected inverted V geometry, device forces and release evidence. [REF inverted_design.py.md]"""

import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import diagonal_rating as limits
from tools.kobe_recovery import diagonal_screen, layout_sizing
from tools.kobe_recovery import inverted_design as design
from tools.kobe_recovery import inverted_review as review
from tools.kobe_recovery.inverted_demands import tips
from tools.kobe_recovery.nodal_refresh import CHANNELS


def test_phase_table_verifies_order_coverage_and_diagonal():
    receipt, estimates = [], []
    for i, name in enumerate(("Openings", "Walls", "Building"), 1):
        coverage = {key: 2 for key in CHANNELS}
        coverage["steel_kPa"] = 0
        spread = dict.fromkeys(("UX", "UY", "UZ", "RX", "RY", "RZ"), 2.0)
        spread["RY"] = 3.0
        receipt.append(
            {
                "name": name,
                "phase": i,
                "csv_sha256": str(i),
                "nodes": 2,
                "equations": 8,
                "refresh": {
                    "delta_" + key: {"nodes": n, "changed": 0, "max": 0}
                    for key, n in coverage.items()
                    if n
                },
                "diagonal": {
                    key: {"min": [2.0, 31], "max": [2 * v, 81], "max_over_min": v}
                    for key, v in spread.items()
                },
            }
        )
        estimates.append(
            {
                "phase": name,
                "csv_sha256": str(i),
                "nodes": 2,
                "equations": 8,
                "coverage": coverage,
                "spread": spread,
                "raw": {"condition_1_lower": 6.0},
                "scaled": {"condition_1_lower": 2.0, "backward_error_inf": 1e-16},
            }
        )
    rows = review.phase_rows(estimates, receipt)
    assert [r[0] for r in rows] == ["Openings", "Walls", "Building"]
    assert "RY" in str(rows[0]) and "31" in str(rows[0]) and "81" in str(rows[0])
    assert all(row[-2:] == ("—", "—") for row in rows)
    energy = {"status": "positive", "min_pivot": 0.125, "factor_defect_1": 1e-15}
    enhanced = [dict(r, energy=energy) for r in estimates]
    assert review.phase_rows(enhanced, receipt)[0][-2:] == ("0.125", "1e-15")
    for a, b in ((estimates[::-1], receipt[::-1]), (estimates[:2], receipt[:2])):
        with pytest.raises(ValueError):
            review.phase_rows(a, b)
    for key, bad in (
        ("nodes", 1),
        ("equations", 6),
        ("csv_sha256", "stale"),
        ("coverage", dict(coverage, wall_kPa=1)),
        ("spread", dict(spread, RY=2.5)),
        ("raw", {"condition_1_lower": float("nan")}),
        ("energy", dict(energy, status="indefinite")),
        ("energy", dict(energy, min_pivot=0)),
        ("energy", dict(energy, factor_defect_1=float("nan"))),
    ):
        changed = [dict(estimates[0], **{key: bad}), *estimates[1:]]
        with pytest.raises(ValueError):
            review.phase_rows(changed, receipt)


def sources():
    return [
        {
            "nodes": [i, i + 5],
            "tag": i,
            "kind": "FVD",
            "parameters": {"Cd": 5471, "alpha": 0.4},
            "storey": 13,
            "axis": "X",
            "bay": "3-BC",
        }
        for i in (1, 2)
    ]


def test_pairs_are_inclined_and_keep_the_lower_ends_and_tags():
    original = sources()
    links = design.legs(original, [[1, 4], [2, 4]], 6200)
    assert original == sources()
    assert [(item["tag"], item["node_i"], item["node_j"]) for item in links] == [
        (1, 1, 4),
        (2, 2, 4),
    ]
    assert all(
        u["parameters"] == {"Cd": 6200, "alpha": 0.4}
        and u["length_m"] == pytest.approx(4.84148737)
        for u in links
    )


@pytest.mark.parametrize(
    "points",
    [[[1, 4], [2, 5]], [[2, 4], [1, 4]], [[1, 6], [2, 6]], [[1, 4]], [[1, 1], [2, 1]]],
)
def test_bad_work_points_rejected(points):
    with pytest.raises(ValueError):
        design.legs(sources(), points, 6200)


def test_duplicate_and_different_bay_rejected():
    for key, value in (("tag", 1), ("bay", "3-GH"), ("kind", "X")):
        pair = sources()
        pair[1][key] = value
        with pytest.raises(ValueError):
            design.legs(pair, [[1, 4], [2, 4]], 6200)


@pytest.mark.parametrize("k", [0, 1])
def test_simultaneous_apex_actions(k):
    links = design.legs(sources(), [[1, 4], [2, 4]], 6200)
    nodes = {"1": [0.0, 0.0, 0.0], "2": [0.0, 0.0, 0.0], "4": [0.0, 0.0, 3.8]}
    nodes["1"][k] = -3
    nodes["2"][k] = 3
    v, h = tips(links, nodes, np.array([[0, 0], [10, 8], [11, -9]]), 0.01)
    col = ("fx_kN", "fy_kN")[k]
    assert v["t_s"] == 0.01 and h["t_s"] == 0.02
    assert v["fz_kN"] == pytest.approx(-18 * 3.8 / design.LENGTH)
    assert v[col] == pytest.approx(-6 / design.LENGTH)
    assert h["fz_kN"] == pytest.approx(-2 * 3.8 / design.LENGTH)
    assert h[col] == pytest.approx(-60 / design.LENGTH)


def test_lowest_eligible_drift_and_force_tiebreak():
    assert limits.FORCE_LIMIT == diagonal_screen.LIMIT == layout_sizing.FORCE_LIMIT
    assert limits.STROKE_LIMIT == diagonal_screen.STROKE == layout_sizing.STROKE_LIMIT
    assert limits.ALLOWANCE == layout_sizing.ALLOWANCE
    trials = []
    for drift, force, stroke in (
        (0.8, 3001, 50),
        (0.81, 2500, 126),
        (0.84, 2900, 42),
        (0.84, 2800, 43),
        (0.9, 2500, 41),
    ):
        bound = {"force": force, "stroke": stroke}
        trials.append(
            {
                "eligible": limits.eligible(bound),
                "bound": bound,
                "checks": [{"drift": drift}],
            }
        )
    assert design.choose(trials) == trials[3]
    with pytest.raises(ValueError):
        design.choose(trials[:2])


def test_schedule_does_not_trust_saved_eligibility(monkeypatch):
    base = {
        "layout": "M2",
        "links": sources(),
        "model_sha256": "source",
        "workbook_sha256": "book",
    }
    points = [[1, 4], [2, 4]]

    def one(_root, _name, c, _basis):
        return {
            "nominal": c,
            "eligible": c < 5471,
            "checks": [
                {"drift": 1 / c, "factor": factor, "speed": 0.06, "force": 2500}
                for factor in (1.0, 0.85, 1.15)
            ],
            "bound": {"force": c * 0.5, "stroke": 110},
        }

    doc = dict(
        base,
        selected="Inverted",
        units_per_bay=2,
        basis="basis",
        nominal=design.COMMON,
        folder=f"Apex/M2/Inverted_{design.COMMON}",
        check_force_kN=design.reserve_force(one(None, None, design.COMMON, None)),
        piston_speed_check=1.30,
        links=design.legs(base["links"], points, design.COMMON),
        trials=[one(None, None, c, None) for c in design.GRID["M2"]],
    )
    monkeypatch.setattr(
        design,
        "shared",
        lambda home: (
            {"M2": (base, points, "basis")},
            {"M2": [one(None, None, c, None) for c in design.GRID["M2"]]},
        ),
    )
    monkeypatch.setattr(design, "trial", one)
    monkeypatch.setattr(design, "read", lambda _path: doc)
    assert design.schedule("M2") == doc
    doc["trials"][-1]["eligible"] = True
    doc.update(nominal=6000, links=design.legs(base["links"], points, 6000))
    with pytest.raises(ValueError, match="Schedule mismatch"):
        design.schedule("M2")


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_ROOT"), reason="Private fitted Kobe evidence"
)
def test_verified_study():
    root = Path(os.environ["M6_INVERTED_ROOT"])
    home = root.parent.parent
    plots = review.kobe(home)
    assert "/*curves*/" not in plots and "M0XYX" in plots and "M6YXY" in plots
    assert plots.count("Response.csv") == 14
    plans, tests = review.sizes(home)
    assert [p[2] for p in plans] == [5200, 5200, 5200]
    assert len(tests) == 12
    assert sum(t[-1] == "Selected" for t in tests) == 3
    assert sum(t[-1] == "Reserve short" for t in tests) == 1
    assert all(t[-1] != "Over limit" for t in tests)
    selected = design.sha(home / "Layouts_Study/Common/Selected/M6.json")
    pilots = review.tower(root / "NodePhases", selected)
    assert len(pilots) == 5 and all(r[-1] == "Unchanged" for r in pilots)
    assert (
        len(
            design.match_grids(
                {m: design.schedule(m, home)["links"] for m in design.GRID}
            )
        )
        == 40
    )
