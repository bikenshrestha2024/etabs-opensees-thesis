"""Checks of the M5 trials with other beams above the steel braces. [REF docs/source/tests/test_outrigger_beam_trials.py.md]"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

FOLDER = Path(__file__).resolve().parents[1] / "docs/validation/20261230_OUTRIGGER_BEAMS"
sys.path.insert(0, str(FOLDER))
import build_trials
import check_trials
import hinge_check
import recorded_pulls
import screen_sizes

ENGINE = '''CURRENT_STUDY = "L5R40"
ROUND_MM = 406.4, 20
def check(plates, PLATE, value, d, key, REQUIRED, TRIAL_SPANS):
    if plates != {PLATE,.040,.045,.050,.055}:
        raise ValueError("plate")
    if value not in ((REQUIRED[key],) if key in TRIAL_SPANS else (650,)):
        raise ValueError("width")
    if d not in ((REQUIRED[key],) if key in TRIAL_SPANS else (1050,)):
        raise ValueError("56 specific square section beams")
'''


@pytest.mark.parametrize("label, width, tube", [("T1", 950, (406.4, 20)), ("T2", 1100, (457, 22.2))])
def test_size_check_of_the_engine_holds_only_the_trial_sizes(label, width, tube):
    space = {}
    exec(build_trials.section_gate(ENGINE, label), space)
    assert space["CURRENT_STUDY"] == "OutriggerBeams" + label and space["ROUND_MM"] == tube
    check = lambda w, d, key="259": space["check"]({.036, .055}, .036, w, d, key, {}, {"259"})
    check(width, 1150)
    check(650, 1050, "1")
    for wrong in ((1175, 1175, "259"), (width, 1200, "259"), (width, 1150, "1")):
        with pytest.raises(ValueError):
            check(*wrong)
    with pytest.raises(ValueError, match="changed"):
        build_trials.section_gate(ENGINE.replace("406.4, 20", "457, 20"), "T2")


def test_beams_stay_within_a_quarter_of_the_clear_span():
    assert build_trials.DEPTH <= 4700 / 4                                                     # NBC 105 Annex A 4.1.1(c)
    assert all(build_trials.DEPTH * .3 < width <= 1300 for width, _ in build_trials.TRIALS.values())      # 4.1.1(a), and not wider than the column


def test_apex_force_of_the_present_brace():
    brace = screen_sizes.tube((406.4, 20))
    area = math.pi * 386.4 * 20
    assert brace["area_mm2"] == pytest.approx(area) and brace["design_tension_kN"] == pytest.approx(area * .345 / 1.1)
    assert brace["apex_no_credit_kN"] == pytest.approx(1.25 * .345 * area * 3.8 / math.hypot(3, 3.8), rel=2e-6)
    assert brace["apex_AISC_kN"] == pytest.approx(.7 * brace["apex_no_credit_kN"])              # stocky brace: both strengths are Ry Fy A
    assert [screen_sizes.tube(t)["width_ok"] for t in ((406.4, 20), (457, 22.2), (508, 18))] == [True, True, False]


def test_recorded_pull_is_the_largest_sum_at_one_instant():
    nodes = {"1": [0, 0, 0], "2": [6, 0, 0], "3": [3, 0, 4], "4": [9, 0, 4]}
    frame = lambda name, a, b, kind="BRACE": dict(category=kind, object=name, nodes=[a, b])
    found = recorded_pulls.pairs(dict(nodes=nodes, frames=[frame("7", 1, 3), frame("8", 3, 2), frame("9", 2, 4), frame("5", 3, 4, "BEAM")]))
    assert found == {3: (4., {"7": pytest.approx(.8), "8": pytest.approx(.8)})}                    # a single brace at joint 4 is no pair
    force = np.array([[100., 0, 0], [-60, 50, 0], [90, 80, 500]])                                  # columns 8, 7 and 9. Row 0 has the largest single force
    pull, row, joint = recorded_pulls.largest(force, {"8": 0, "7": 1, "9": 2}, found)
    assert (row, joint) == (2, 3) and pull == pytest.approx(136.)


def test_brace_ends_are_hinges_in_both_models():
    truss, linear, fibre, fixed = (hinge_check.push(k) for k in ("truss", "released", "fibre", "fixed"))
    for model in (linear, fibre):
        assert model["brace_force_kN"] == pytest.approx(truss["brace_force_kN"], rel=.003) and model["end_moment_kNm"] < 1e-6
    assert fixed["end_moment_kNm"] > 20
    curve = hinge_check.buckle(60)
    assert curve["peak_kN"] == pytest.approx(curve["code_buckling_kN"], rel=.06)


def test_summary_counts_members_and_reasons():
    row = lambda use, reason="": dict(use=use, reason=reason)
    result = dict(name="T1", share=.3, beams=[row(.9), row(1.2, "A;B"), row(1.1, "A")], columns=[row(.5)], joints=[dict(ratio=2.)], walls=[row(.2)],
                  coupling_beams=[row(math.inf, "C")], braces=[row(.7)])
    beams, columns, joints, *_, coupling, braces = check_trials.summary(result)
    assert (beams["checked"], beams["over"], beams["largest_use"], beams["reasons"]) == (3, 2, 1.2, "A; B")
    assert columns["over"] == 0 and coupling["over"] == 1 and braces["largest_use"] == .7 and joints["checked"] == 1


def test_softest_storey_is_found_in_both_tests():
    shear, stiffness = [100., 90., 80., 60., 30.], [50., 60., 50., 80., 40.]                      # storey 3 is 50 / 80 of the storey above
    rows, moved = [], 0.
    for i, (v, k) in enumerate(zip(shear, stiffness)):
        moved += v / k
        for sign, factor in (("POS", 1), ("NEG", -1)):
            for side, extra in (("plus", .1), ("minus", -.1)):
                rows.append(dict(case=f"ESM_ULS_E_X_{sign}_PARALLEL_XE{side}", axis="X", storey=i + 1, master_first_mm=factor * moved + extra, storey_shear_kN=factor * v))
    found = check_trials.softest(rows, "ULS", "X")
    assert (found["stiffness_adjacent_storey_X"], found["stiffness_three_storey_X"]) == (3, 1)
    assert found["stiffness_adjacent_X"] == pytest.approx(50 / 80) and found["stiffness_three_X"] == pytest.approx(3 * 50 / 190)
