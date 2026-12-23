"""The coupling-beam connection must not act as a column beside the wall.

[REF docs/validation/20261223_JAMB_LINK_LOAD_SHEDDING.md]
"""
import numpy as np
import pytest

from components.model import lintel_beam_hinge as LB
from components.nonlinear_time_history import wall_coupling_checks as checks
from components.sections import coupling_beam_hinge as H

ops = pytest.importorskip("openseespy.opensees")
E, NU, T, STOREY, SILL = 33.5e6, .2, .6, 3.5, 2.


def _coupled_wall(connection, dx, rows, load, storeys=3):
    """Two 4 m piers with 2 m openings and 1.5 m headers. ``connection`` None keeps the header shells."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    xs = np.linspace(0., 10., round(10 / dx) + 1)
    zs = [0.]
    for s in range(storeys):
        for low, high in ((0., SILL), (SILL, STOREY)):
            n = rows(high - low)
            zs += [s * STOREY + low + (high - low) * (k + 1) / n for k in range(n)]
    tag = lambda i, k: k * len(xs) + i + 1
    shells = []
    for k in range(len(zs) - 1):
        header = (zs[k] + zs[k + 1]) / 2 % STOREY > SILL
        for i in range(len(xs) - 1):
            x = (xs[i] + xs[i + 1]) / 2
            if not 4 < x < 6 or (header and connection is None):
                shells.append(dict(object=f"P{x < 5}", category="SHEAR WALL", x=x, z=(zs[k] + zs[k + 1]) / 2,
                                   nodes=[tag(i, k), tag(i + 1, k), tag(i + 1, k + 1), tag(i, k + 1)]))
    used = {n for s in shells for n in s["nodes"]}
    plan, at = {}, lambda v: int(np.argmin(np.abs(xs - v)))
    if connection:
        for s in range(storeys):
            kb, kt = (int(np.argmin(np.abs(np.array(zs) - (s * STOREY + z)))) for z in (SILL, STOREY))
            r = dict(axis=0, z_bottom=zs[kb], z_top=zs[kt], s_left=4., s_right=6., e_kpa=E, nu=NU, tw_m=T, depth_m=1.5,
                     ln_m=2., basis="TBI", backbone=None, vu_kN=0, vn_kN=0, status="", nbc105_5_5={})
            for name, i in (("left", at(4)), ("mid", at(5)), ("right", at(6))):
                r[name + "_bottom"], r[name + "_top"] = tag(i, kb), tag(i, kt)
            used |= {r["mid_bottom"], r["mid_top"]}
            plan[f"B{s}"] = r
    nodes = {str(tag(i, k)): [float(x), 0., z] for k, z in enumerate(zs) for i, x in enumerate(xs) if tag(i, k) in used}
    off = max(used) + 1
    nodes[str(off)] = [5., 1., STOREY]          # one floor node off the wall plane
    for n, p in nodes.items():
        ops.node(int(n), *p)
        ops.fix(int(n), *([1] * 6 if p[2] == 0 or int(n) == off else [0, 1, 0, 1, 0, 1]))
    ops.section("ElasticMembranePlateSection", 1, E, NU, T, 0.)
    for e, s in enumerate(shells, 1):
        ops.element("ShellMITC4", e, *s["nodes"], 1)
    data = dict(nodes=nodes, diaphragms=[], shells=[*shells, dict(object="F", category="FLOOR", nodes=[off])])
    labels = {}
    if plan:
        _, labels = LB.build_lintel_beam_hinges(ops, data, plan, connection=connection)
        for n in set(ops.getNodeTags()) - {int(n) for n in nodes}:
            ops.fix(n, 0, 1, 0, 1, 0, 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for i, x in enumerate(xs):
        if x <= 4 or x >= 6:
            w = dx / 8 / (2 if x in (0., 4., 6., 10.) else 1)
            ops.load(tag(i, len(zs) - 1), *[w * v for v in load], 0., 0., 0.)
    ops.system("UmfPack")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    ops.reactions()         # refreshes the shell stresses after the one-step linear solve
    return data, labels


def _strip_stress(data):
    """Mean vertical stress of the 1 m wall strip left of the second opening, over the beam depth."""
    rows = [e for e, s in enumerate(data["shells"], 1) if "x" in s and 3 < s["x"] < 4 and STOREY + SILL < s["z"] < 2 * STOREY]
    return np.mean([np.array(ops.eleResponse(e, "stresses")).reshape(4, 8)[:, 1].mean() for e in rows]) / T


@pytest.fixture(autouse=True)
def gross_beam(monkeypatch):
    """Full gross beam stiffness, so a fine gross shell mesh is the reference."""
    monkeypatch.setattr(H, "stiffness_factors", lambda *a: (1., None))
    yield
    ops.wipe()


def test_wall_beside_the_beam_keeps_its_axial_load():
    load, coarse = (0., 0., -8000.), lambda h: 1 if h < 1.8 else 2
    fine = _strip_stress(_coupled_wall(None, .25, lambda h: round(h / .25), load)[0])
    new = _strip_stress(_coupled_wall(LB.JAMB_CONNECTION, 1., coarse, load)[0])
    old = _strip_stress(_coupled_wall("RIGID_ARMS", 1., coarse, load)[0])
    assert new / fine == pytest.approx(1., abs=.15)
    assert old / fine < .65         # the defect: the old links carried the rest


def test_beam_shear_goes_half_to_each_jamb_node():
    _, labels = _coupled_wall(LB.JAMB_CONNECTION, 1., lambda h: 1 if h < 1.8 else 2, (1000., 0., 0.))
    ties = {t: v for t, v in labels.items() if v["category"] == "LINTEL_JAMB_SHEAR_TIE"}
    assert len(ties) == 6
    for tag, label in ties.items():
        force = np.array(ops.eleResponse(tag, "globalForce")).reshape(5, 6)[:, 2]
        assert abs(force[0]) > 10
        np.testing.assert_allclose(force[1:], [-force[0] / 2, -force[0] / 2, 0., 0.], atol=1e-6 * abs(force[0]))
        assert ops.eleNodes(tag) == label["nodes"]


def test_every_pier_cut_still_balances_the_load(tmp_path, monkeypatch):
    load = (1000., 0., -8000.)
    data, _ = _coupled_wall(LB.JAMB_CONNECTION, 1., lambda h: 1 if h < 1.8 else 2, load)
    walls = [k for k, s in enumerate(data["shells"]) if "x" in s]
    element_map = {}
    for k in walls:
        element_map.setdefault("AREA:" + data["shells"][k]["object"], []).append(k + 1)
    payload = dict(nodes=data["nodes"], shells=[data["shells"][k] for k in walls])
    piers = {f"X{side}": [k for k, s in enumerate(payload["shells"]) if (s["x"] < 5) == side] for side in (True, False)}
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: piers)
    cuts = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    now = cuts.forces()
    levels = {c["z_m"] for c in cuts.cuts}
    assert len(levels) == 9
    for z in levels:
        both = now[[k for k, c in enumerate(cuts.cuts) if c["z_m"] == z]].sum(axis=0)
        assert abs(both[1] + both[3]) == pytest.approx(8000., rel=1e-6)
        assert abs(both[0] + both[2]) == pytest.approx(1000., rel=1e-3)
    # Beside a beam the walls carry the axial force; only half of the beam shear passes in the ties.
    beside = [k for k, c in enumerate(cuts.cuts) if c["z_m"] % STOREY == SILL]
    assert np.abs(now[beside, 3]).max() < .1 * np.abs(now[beside, 1]).min()


def test_unknown_connection_is_refused():
    with pytest.raises(ValueError, match="jamb connection"):
        LB.jamb_link({}, True, True, "OTHER")
