"""Beam schedule regressions. [REF docs/validation/CHS457_BEAM_BARS.md]"""

from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import chs457_beam_bars as bars

STUDY = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/BeamBars"


def table(name):
    return bars.frame.rows(STUDY / (name + ".csv"))


def test_gravity_recovers_half_live_and_rejects_missing_layout():
    a = SimpleNamespace(frame_g=np.array([110.0, 135.0, 103.0] * 7))
    labels = [
        (n, "", tag)
        for n in bars.NAMES
        for tag in ("gravity", "ULS_gravity", "uls_X_E0")
    ]
    np.testing.assert_allclose(bars._gravity(a, labels), 105.0)
    with pytest.raises(ValueError, match="layout order"):
        bars._gravity(a, labels[:-1])


def test_wall_face_offsets_and_larger_sway_pair():
    span = {"segments": [0, 1], "half_width_m": [0, 0.625], "start_m": 0, "end_m": 6}
    ends = {
        "START": {"Mr_hogging_kNm": 600, "Mr_sagging_kNm": 410},
        "END": {"Mr_hogging_kNm": 660, "Mr_sagging_kNm": 230},
    }
    gravity = np.zeros((2, 7, 2, 2, 6))
    gravity[:, 3, 0, :, 2] = -100.0
    gravity[:, 3, 1, :, 2] = 100.0
    clear, v, layout, sway = bars._simple(gravity, span, ends)
    assert clear == pytest.approx(5.075)
    assert layout == "M3"
    assert v == pytest.approx(100 + 32.5 / clear)
    assert sway == pytest.approx(1.4 * (410 + 660) / clear)


def test_repeated_stacks_and_transfer_exceptions():
    members = table("Members")
    assert len(members) == len({r["beam"] for r in members}) == 750
    assert Counter(int(r["level"]) for r in members) == {k: 30 for k in range(1, 26)}
    marks = {r["mark"] for r in table("Marks")}
    stacks = defaultdict(set)
    for r in members:
        level = int(r["level"])
        assert r["band"] == bars.band(level)
        assert {r["start"], r["middle"], r["end"]} <= marks | {""}
        if level not in bars.TRANSFER:
            assert r["full_span"] == "True"
        key = tuple(r[k] for k in ("band", "x1_m", "y1_m", "x2_m", "y2_m"))
        stacks[key].add((r["start"], r["middle"], r["end"]))
    assert len(stacks) == 210 and all(len(v) == 1 for v in stacks.values())
    assert sum(x["full_span"] == "True" for x in members) == 658


def test_zone_resistance_trace_and_tamper_detection():
    rows = table("Schedule")
    assert len(rows) == len({(r["beam"], r["zone"]) for r in rows}) == 1786
    b = [
        {"beam": r["beam"], "zone": r["zone"], "z_m": float(r["level"]) * 3.8}
        for r in rows
    ]
    restored = bars.apply_schedule(b, rows[::-1])
    assert len(restored) == 1786 and "top" not in b[0]
    for candidate, r in zip(restored, rows, strict=True):
        assert r["screen"] == "SECTION ONLY"
        assert (
            max(
                float(r["flexure_use"]),
                float(r["combined_hoop_use"]),
                float(r["steel_only_use"]),
            )
            <= 1
        )
        assert float(r["N_abs_max_kN"]) == 0
        assert float(r["stress_MPa"]) <= float(r["stress_limit_MPa"])
        assert float(r["first_link_mm"]) <= 50
        assert int(r["spacing_mm"]) == (75 if int(r["level"]) in bars.TRANSFER else 100)
        for k in bars.FACES:
            n, db, layers = candidate[k]
            assert n % layers == 0 and float(r[k + "_clear_mm"]) >= max(db, 25)
            assert float(r[k + "_Ld_mm"]) == 36 * db
        if r["zone"] != "MIDDLE":
            assert float(r["As_bottom_mm2"]) >= 0.5 * float(r["As_top_mm2"])
    with pytest.raises(ValueError, match="coverage"):
        bars.apply_schedule(b, rows[:-1] + rows[:1])
    rows[0]["Mr_sagging_kNm"] = "99999"
    with pytest.raises(ValueError, match="resistance"):
        bars.apply_schedule(b, rows)


def test_scope_and_open_details_are_retained():
    q = table("Summary")
    assert len(q) == 42 and sum(int(r["cases"]) for r in q) == 266
    assert {(r["model"], r["group"]) for r in q} == {
        (n, k) for n in bars.NAMES for k in bars.frame.ACTIONS
    }
    assert all(int(r["flags"]) == int(r["shared_link_flags"]) == 0 for r in q)
    ends = table("Ends")
    assert Counter(x["support"] for x in ends) == {
        "INTERIOR": 700,
        "EXTERIOR": 550,
        "WALL": 250,
    }
    assert (
        min(float(x["trial_lane_gap_mm"]) for x in ends if x["support"] != "WALL") >= 11
    )
    assert all(r["release"].startswith("OPEN") for r in ends)
    assert all(r["trial_stub_mm"] for r in ends if r["support"] == "EXTERIOR")
    assert {
        r["beam"]
        for r in ends
        if r["trial_return_planes_mm"] == bars.hooks._fmt([210, 305])
    } == {"287", "295", "321", "331"}


def test_single_layer_stagger_keeps_opposing_curves_apart():
    import numpy as np

    face = bars.rc.Face(4, 40, 1)
    assert bars.hooks._planes(face, face, 0, 0) is None
    extension, (x, y), gap = bars._staggered_returns(face, face)
    assert extension == 400 and gap >= 40
    t = np.linspace(0, np.pi / 2, 301)

    def line(plane):
        return np.vstack(
            (
                np.column_stack((plane - 180 + 180 * np.sin(t), 241 - 180 * np.cos(t))),
                np.column_stack((np.full(481, plane), np.arange(241, 722))),
            )
        )

    a, b = line(x), line(y)
    b[:, 1] = 1000 - b[:, 1]
    assert (
        np.min(np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)) >= gap + 40 - 1e-6
    )
