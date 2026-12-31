"""Shear of the beam-column joints in a nonlinear run. [REF docs/source/components/nonlinear_time_history/joint_shear.py.md]"""
import numpy as np
import pytest

from components.nonlinear_time_history import joint_shear

BEAM = ["N", "VY", "VZ", "T", "MY_I", "MZ_I", "MY_J", "MZ_J"]


class Saved:
    """Two beams along X on both sides of node 2 and the columns below and above it, at two moments."""

    def __init__(self, beams, columns):
        self.index = dict(groups=[dict(category="BEAM", tags=[101, 102]), dict(category="COLUMN", tags=[103, 104])])
        self.time, self.values = np.array([0., .02]), dict(BEAM=np.array(beams, float), COLUMN=np.array(columns, float))

    def group(self, category):
        return ["a", "b"], BEAM, self.values[category]


def frames():
    along_x, upright = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]]
    return {1: dict(category="BEAM", nodes=[1, 2], basis=along_x), 2: dict(category="BEAM", nodes=[2, 3], basis=along_x),
            3: dict(category="COLUMN", nodes=[10, 2], basis=upright), 4: dict(category="COLUMN", nodes=[2, 20], basis=upright)}


def state(**given):
    return [given.get(k, 0.) for k in BEAM]


STRENGTH = [dict(node=n, column=c, storey=s, direction=d, beam_faces=4, joint_strength_kN=2000., joint_steel_provided_mm2=1000.) for n, c, s in ((2, "7", 1), (20, "8", 2)) for d in "XY"]


def test_sway_adds_both_beams_and_takes_the_column_shear_off():
    """M/z of both beams is 500 kN each. The column below carries 300 kN, so 700 kN of shear stay in the joint."""
    beams = [[state(), state()], [state(MY_J=450.), state(MY_I=450.)]]
    columns = [[state(), state()], [state(VY=-300.), state()]]
    row, other, *_ = joint_shear.rows(Saved(beams, columns), frames(), STRENGTH, {1: .9, 2: .9}, 100)
    assert (row["check"], row["member"], row["storey"], row["direction"]) == ("joint_shear", "7", 1, "X")
    assert row["demand"] == pytest.approx(700.) and row["limit"] == pytest.approx(2000 + 1000 * 550 / 1e3)
    assert row["use"] == pytest.approx(700 / 2550) and row["concrete_use"] == pytest.approx(.35) and row["time_s"] == pytest.approx(.02)
    assert other["direction"] == "Y" and other["demand"] == 0.


def test_gravity_moments_of_both_sides_cancel_and_axial_force_counts_by_half():
    beams = [[state(MY_J=-450.), state(MY_I=450.)], [state(MY_J=-450., N=-400.), state(MY_I=450.)]]
    row, *_ = joint_shear.rows(Saved(beams, [[state(), state()]] * 2), frames(), STRENGTH, {1: .9, 2: .9}, 100)
    assert row["demand"] == pytest.approx(200.)


def test_a_joint_without_strength_is_an_error():
    with pytest.raises(ValueError, match="joints without"):
        joint_shear.rows(Saved([[state(), state()]] * 2, [[state(), state()]] * 2), frames(), [], {1: .9, 2: .9}, 100)


def test_lever_arm_comes_from_the_real_bars():
    """0.9 times the distance from the pressed edge to the bars that pull, the smaller of both faces."""
    assert joint_shear.lever_arm(1050., [(0., 460., 1000.), (0., -470., 1000.), (0., 0., 113.)]) == pytest.approx(.9 * (525 + 460) / 1e3)
