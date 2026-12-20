"""Solver-free dimensional and provenance controls for the mesh view."""

import numpy as np
import pytest

from tools.kobe_recovery import layout_mesh as mesh


def test_rectangle_and_warp():
    q = np.array([[[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 1.0, 0.0], [0.0, 1.0, 0.0]]])
    r = mesh.quality(q)
    assert r == {
        "min_edge_m": 1.0,
        "max_edge_m": 2.0,
        "max_aspect": 2.0,
        "min_scaled_jacobian": 1.0,
        "max_warp_mm": 0.0,
    }
    q[0, 3, 2] = 0.01
    assert mesh.quality(q)["max_warp_mm"] == pytest.approx(10.0)


@pytest.mark.parametrize("indices", [(0, 1, 2, 1), (0, 2, 1, 3)])
def test_invalid_quads(indices):
    q = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    with pytest.raises(ValueError):
        mesh.quality(q[list(indices)][None])


def test_patch_grouped_by_shell_and_restraint(tmp_path):
    p = tmp_path / "test.csv"
    raw = "shell,pitch_m,line_rotation,panels,load_kN,recovered_kN,left_mm,right_mm,f1_Hz,f2_Hz\n"
    for i, name in enumerate(("ShellDKGQ", "ShellMITC4"), start=1):
        for label in ("rotation_fixed", "rotation_free"):
            for pitch in ("local", "1.0", "0.5", "0.25", "0.125"):
                raw += f"{name},{pitch},{label},48,18,18,{-i if pitch == '0.125' else -2},-2,10,11\n"
    p.write_text(raw)
    records = mesh.convergence(p)
    assert records[0]["disp_error_pct"] == 100
    assert records[-2]["disp_error_pct"] == 0
    p.write_text(raw + raw.splitlines()[-1] + "\n")
    with pytest.raises(ValueError):
        mesh.convergence(p)
