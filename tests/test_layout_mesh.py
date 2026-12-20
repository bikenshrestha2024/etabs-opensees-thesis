"""Solver-free dimensional and provenance controls for the mesh view."""

import numpy as np
import pytest

from tools.kobe_recovery import layout_mesh as mesh
from tools.kobe_recovery.core_patch import template


def _patch():
    cells = template()
    ids = {p: i for i, p in enumerate(sorted({p for q in cells for p in q}), 1)}
    xyz = {i: [*p, 3.8] for p, i in ids.items()}
    floors = [[ids[p] for p in q] for q in cells]
    edges = [((x, y), (x + 1, y)) for x in range(10, 14) for y in (6, 12)] + [
        ((12, y), (12, y + 1)) for y in range(6, 12)
    ]
    walls = []
    for a, b in edges:
        tag = len(xyz) + 1
        xyz[tag], xyz[tag + 1] = [*a, 0], [*b, 0]
        walls.append([tag, tag + 1, ids[b], ids[a]])
    mass = {str(i): 1.0 for i in ids.values()}
    return xyz, floors, walls, mass


def test_core_square_edges_and_floor_mass():
    xyz, floors, walls, mass = _patch()
    r = mesh.core_interfaces(xyz, floors, walls, mass)
    assert r["mass_centre_m"] == pytest.approx([12, 9])
    assert len(r["wall_edges_m"]) == 14
    assert r["junctions_m"] == [(12, 6), (12, 12)]
    assert len(r["squares_m"]) == 4
    # Move the nodal centre of mass without moving the two wall junctions.
    mass["1"] += 1
    r = mesh.core_interfaces(xyz, floors, list(reversed(walls)), mass)
    assert r["mass_centre_m"][0] < 12
    assert r["junctions_m"] == [(12, 6), (12, 12)]


def test_equal_coordinates_cannot_prove_shared_wall_nodes():
    xyz, floors, walls, mass = _patch()
    duplicate = len(xyz) + 1
    xyz[duplicate] = xyz[walls[2][2]]
    walls[2][2] = duplicate
    with pytest.raises(ValueError, match="wall edges"):
        mesh.core_interfaces(xyz, floors, walls, mass)


def test_changed_template_and_bad_mass_block_display():
    xyz, floors, walls, mass = _patch()
    with pytest.raises(ValueError, match="template"):
        mesh.core_interfaces(xyz, floors[1:], walls, mass)
    mass["1"] = float("nan")
    with pytest.raises(ValueError, match="mass"):
        mesh.core_interfaces(xyz, floors, walls, mass)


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
