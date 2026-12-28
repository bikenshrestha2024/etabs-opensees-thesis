"""Floor loads must reach the supports through the beams. [REF docs/source/tests/test_load_path.py.md]"""
import openseespy.opensees as ops
import pytest

from components.gravity import load_path
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.shared.shell_actions import FLOOR_SHELL


def _bay(shell, braces=(), dampers=()):
    """One 6 m bay: four columns, four edge beams, one beam in the middle and a 140 mm slab on the 1.5 m mesh."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    n, node, points = 4, lambda i, j: 1 + i * 5 + j, {}
    for i in range(n + 1):
        for j in range(n + 1):
            points[node(i, j)] = (1.5 * i, 1.5 * j, 3.8)
    feet = {100 + k: (x, y, 0.) for k, (x, y) in enumerate(((0., 0.), (6., 0.), (0., 6.), (6., 6.)))}
    for tag, xyz in {**points, **feet}.items():
        ops.node(tag, *xyz)
    for tag in feet:
        ops.fix(tag, *[1] * 6)
    ops.uniaxialMaterial("Elastic", 9, 2e8)
    ops.geomTransf("Linear", 1, 0., 0., 1.)
    ops.geomTransf("Linear", 2, 1., 0., 0.)
    E, frames, shells = 33541020., [], []
    lines = {"south": [node(i, 0) for i in range(5)], "north": [node(i, 4) for i in range(5)], "west": [node(0, j) for j in range(5)],
             "east": [node(4, j) for j in range(5)], "middle": [node(i, 2) for i in range(5)]}
    for name, line in lines.items():
        frames += [dict(object=name, category="BEAM", nodes=[a, b]) for a, b in zip(line, line[1:])]
    frames += [dict(object=f"column {k}", category="COLUMN", nodes=[foot, top]) for k, (foot, top) in enumerate(zip(feet, (node(0, 0), node(4, 0), node(0, 4), node(4, 4))))]
    for foot in braces:
        ops.element("corotTruss", FRAME_SOLVER_TAG_BASE + len(frames), foot, 11, .02, 9)
        frames.append(dict(object=f"brace {foot}", category="BRACE", nodes=[foot, 11]))
    frames += [dict(object=f"damper brace {foot}", category="BRACE", nodes=[foot, 11]) for foot in dampers]          # listed, but not built
    for k, f in enumerate(frames):
        if f["category"] == "BRACE":
            continue
        beam = f["category"] == "BEAM"
        w, d = (.3, .6) if beam else (.6, .6)
        ops.element("elasticBeamColumn", FRAME_SOLVER_TAG_BASE + k, *f["nodes"], w * d, E, E / 2.4, .004, .35 * w * d ** 3 / 12, .35 * d * w ** 3 / 12, 1 if beam else 2)
    ops.section("ElasticMembranePlateSection", 1, E / .5, .2, .14 * .5, 0.)
    loads = {}
    for i in range(n):
        for j in range(n):
            corners = [node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)]
            ops.element(shell, FRAME_SOLVER_TAG_BASE + len(frames) + len(shells), *corners, 1)
            shells.append(dict(category="FLOOR", nodes=corners, area=2.25))
            for c in corners:
                loads.setdefault(str(c), [0.] * 6)[2] -= 1.5 * 2.25 / 4
    return dict(nodes={**points, **feet}, frames=frames, shells=shells, unfactored_patterns={"Floor Finish": loads, "Empty": {}},
                load_provenance=[dict(pattern="Floor Finish", component="area_load")])


@pytest.mark.parametrize("shell, status", ((FLOOR_SHELL, "PASS"), ("ShellMITC4", "FAIL")))
def test_the_check_sees_a_slab_that_takes_the_load_of_the_beams(monkeypatch, shell, status):
    monkeypatch.setattr(load_path, "SUPPORTS", 4)
    row, = load_path.trace(_bay(shell))
    ops.wipe()
    assert row["status"] == status
    assert row["applied_kN"] == pytest.approx(54.) and row["supports_kN"] == pytest.approx(54.) and row["floor_kN_m2"] == pytest.approx(1.5)
    assert row["base_columns_percent"] == pytest.approx(100.)
    assert row["braces_bring_percent"] == 0. and row["beams_bring_percent"] + row["slab_brings_percent"] == pytest.approx(100.)


def test_a_missing_support_is_found():
    row, = load_path.trace(_bay(FLOOR_SHELL))            # four supports instead of 32
    ops.wipe()
    assert row["status"] == "FAIL"


def test_a_brace_under_the_floor_is_not_counted_as_slab():
    """Two braces from the feet of the south columns to the middle of the south beam take a part of the load."""
    payload = _bay(FLOOR_SHELL, braces=(100, 101))
    row, = load_path.trace(payload)
    ops.wipe()
    assert row["braces_bring_percent"] > 5. and row["applied_kN"] == pytest.approx(row["supports_kN"])
    assert sum(row[k] for k in ("beams_bring_percent", "braces_bring_percent", "slab_brings_percent")) == pytest.approx(100.)


def test_a_brace_with_a_damper_carries_no_gravity_load(monkeypatch):
    """The elastic model leaves out the braces that hold a damper, but the payload still lists them."""
    monkeypatch.setattr(load_path, "SUPPORTS", 4)
    payload = _bay(FLOOR_SHELL, dampers=(100, 101))
    hosts = [f["object"] for f in payload["frames"] if f["object"].startswith("damper")]
    with pytest.raises(ValueError, match="not in the model"):       # a steel brace that got lost must not pass as a damper
        load_path.trace(payload, left_out=hosts[:1])
    row, = load_path.trace(payload, left_out=hosts)
    ops.wipe()
    assert row["braces_bring_percent"] == 0. and row["status"] == "PASS"


def test_live_intensity_uses_only_loaded_floor_objects():
    """Separate roof area and floor area. [REF docs/source/tests/test_load_path.py.md]"""
    payload = dict(shells=[dict(category="FLOOR", object=n, area=a)
                            for n, a in [(1, 240.), (1, 240.), (2, 480.), (3, 480.)]],
                   load_provenance=[dict(pattern=k, component="area_load", source="AREA:" + str(n))
                                    for k, n in [("Roof Live", 1), ("Roof Live", 1), ("Live", 2), ("Live", 3)]])
    assert load_path._floor_intensity(payload, "Roof Live", 720.) == pytest.approx(1.5)
    assert load_path._floor_intensity(payload, "Live", 3840.) == pytest.approx(4.)
    payload["load_provenance"].append(dict(pattern="Roof Live", component="area_load", source="AREA:unknown"))
    assert load_path._floor_intensity(payload, "Roof Live", 720.) is None
