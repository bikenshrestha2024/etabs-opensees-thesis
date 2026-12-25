"""The linear model, its mesh check, the script export and both Studios must show the same coupling beam elements.

[REF docs/source/components/model/lintel_beam_hinge.py.md]
"""
import json
from types import SimpleNamespace

import pytest

from components.model import lintel_beam_hinge as LB

STUDY = dict(core_trial=dict(beam_shell_objects=["H"]))


@pytest.fixture
def wall(tmp_path, monkeypatch):
    """Two 2 m piers with one door between them, a 1.5 m deep beam above it and one floor panel behind the wall."""
    nodes, shells = {}, []
    for k, z in enumerate((0., 2.3, 3.8)):
        for i in range(5):
            nodes[str(10 * k + i + 1)] = [6. + [0., 2., 3., 4., 6.][i], 6., z]
    nodes["31"], nodes["32"] = [6., 8., 3.8], [8., 8., 3.8]
    panel = lambda name, i, k, kind="SHEAR WALL": dict(object=name, category=kind, nodes=[10 * k + i + 1, 10 * k + i + 2, 10 * k + i + 12, 10 * k + i + 11],
                                                       properties=dict(property="W600", thickness=.6, E=3e7, nu=.2, material="M45"))
    shells = [panel("P1", 0, 0), panel("P1", 0, 1), panel("H", 1, 1), panel("H", 2, 1), panel("P2", 3, 0), panel("P2", 3, 1)]
    shells.append(dict(panel("S", 0, 2, "FLOOR"), nodes=[21, 22, 32, 31]))
    register = tmp_path / "openings.json"
    register.write_text(json.dumps(dict(objects=[dict(id="H", story="Story1", bay="W21")])), encoding="utf-8")
    monkeypatch.setenv("OPENSEES_LINTEL_OBJECTS_JSON", str(register))
    monkeypatch.setenv("OPENSEES_LINTEL_SPANDREL_BAY_MAP", '{"S1": "W21"}')
    monkeypatch.delenv("OPENSEES_LINTEL_BEAM_HINGE", raising=False)
    return dict(nodes=nodes, shells=shells, frames=[], diaphragms=[], supports={str(n): [1] * 6 for n in (1, 2, 4, 5)})


def _build(ops, data, parts):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in data["nodes"].items():
        if tag != "3":
            ops.node(int(tag), *xyz)
    for tag, flags in data["supports"].items():
        ops.fix(int(tag), *flags)
    ops.section("ElasticMembranePlateSection", 1, 3e7, .2, .6, 0.)
    tag = 100000
    for shell in data["shells"]:
        if shell["object"] not in parts["plan"]:
            tag += 1
            ops.element("ShellMITC4", tag, *shell["nodes"], 1)
    return LB.build_lintel_beam_hinges(ops, data, parts["plan"])


def test_parts_are_the_elements_that_the_solver_gets(wall):
    ops = pytest.importorskip("openseespy.opensees")
    parts = LB.coupling_beam_parts(wall, STUDY)
    built, _ = _build(ops, wall, parts)
    assert parts["objects"] == built
    assert {e["tag"]: e["nodes"] for e in parts["elements"]} == {t: list(ops.eleNodes(t)) for t in built["H"]}
    assert {n: list(ops.nodeCoord(n)) for n in parts["nodes"]} == {n: pytest.approx(xyz) for n, xyz in parts["nodes"].items()}
    beams = [e for e in parts["elements"] if e["category"] == "LINTEL_BEAM"]
    assert len(beams) == 2 and all(parts["nodes"][n][2] == pytest.approx(3.05) for e in beams for n in e["nodes"])
    assert LB.coupling_beam_parts(wall, {})["objects"] == parts["objects"], "a model outside the size study gets the same beams"
    ops.wipe()


def test_mesh_check_accepts_the_beams_and_refuses_a_model_without_them(wall):
    ops = pytest.importorskip("openseespy.opensees")
    from components.model.linear_domain import read_domain

    parts = LB.coupling_beam_parts(wall, STUDY)
    _build(ops, wall, parts)
    model = dict(wall, nodes={k: v for k, v in wall["nodes"].items() if k != "3"})
    nodes, elements = read_domain(ops, model, {}, [], [1, 2, 4, 5], parts)
    assert {"COUPLING BEAM": 2, "SHEAR WALL": 4, "FLOOR": 1} == {
        k: sum(e["family"] == k for e in elements) for k in ("COUPLING BEAM", "SHEAR WALL", "FLOOR")}
    assert all(e["source"] == "H" for e in elements if e["family"].startswith("COUPLING BEAM"))
    assert sum(n["role"] == "coupling beam" for n in nodes) == 4
    with pytest.raises(ValueError, match="node inventory"):
        read_domain(ops, model, {}, [], [1, 2, 4, 5])
    ops.wipe()


@pytest.mark.parametrize("setting, shells, beams", [("", 5, 2), ("OFF", 7, 0)])
def test_both_studios_show_the_coupling_beam_as_a_beam(wall, tmp_path, monkeypatch, setting, shells, beams):
    from components.ui import opensees_studio as studio
    from components.ui.opensees_studio_project import write_installed_case_project

    monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", setting)
    config = tmp_path / "config.json"
    config.write_text(json.dumps(STUDY), encoding="utf-8")
    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_path=config, payload=wall)
    project = json.loads(write_installed_case_project(case).read_text(encoding="utf-8"))
    found = [e for e in project["elements"] if e["group"] == "COUPLING BEAM"]
    assert len(found) == beams and sum(e["kind"] == "shell" for e in project["elements"]) == shells
    assert len({e["tag"] for e in project["elements"]}) == len(project["elements"])
    places = {n["tag"] for n in project["nodes"]}
    assert all(set(e["nodes"]) <= places for e in project["elements"])
    if beams:
        section = next(s for s in project["sections"] if s["tag"] == found[0]["sec"])
        assert (section["name"], section["b"], section["h"]) == ("Coupling beam 600 x 1500", 600., 1500.)
        assert section["Iy"] == pytest.approx(600 * 1500 ** 3 / 12 * .07 * 2. / 1.5) and section["A"] == pytest.approx(9e5)
    other = json.loads(studio.write_portable_case_project(case).read_text(encoding="utf-8"))
    assert sum(e["type"] == "ShellMITC4" for e in other["elements"]) == shells
    assert sum(e["name"] == "COUPLING BEAM H" for e in other["elements"]) == beams


def test_workflow_audit_expects_the_mesh_with_the_beam_elements(wall, tmp_path, monkeypatch):
    """The audit of the seven layouts knew one fixed element count. The beams above the doors change it."""
    from components.model.r90_workflow import mesh_counts

    config = tmp_path / "config.json"
    config.write_text(json.dumps(STUDY), encoding="utf-8")
    case = SimpleNamespace(payload=wall, config_path=config)
    new = mesh_counts(case, 20)
    monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", "OFF")
    old = mesh_counts(case, 20)
    assert old == dict(nodes=11272, elements=15570, frames=3770, shells=10600, connectors=1200)
    assert {k: new[k] - old[k] for k in old} == dict(nodes=4, elements=9, frames=9, shells=-2, connectors=2), "one beam above one door"


def test_every_model_that_can_take_beams_gets_them(wall, tmp_path, monkeypatch):
    """The project owner asked for beam elements in all models. Only a request or a mesh with one panel per door keeps shells."""
    assert LB.coupling_beam_basis({}, "elastic", wall) == "TBI"
    assert LB.coupling_beam_basis(dict(core_trial=dict(guided_header=True)), "elastic", wall) == "", "a comparison of shells stays one"
    assert LB.coupling_beam_basis({}, "elastic", dict(wall, shells=[s for s in wall["shells"] if s["object"] != "H"])) == "", "no doors"
    one_panel = [s for s in wall["shells"] if s["object"] != "H"] + [next(s for s in wall["shells"] if s["object"] == "H")]
    assert LB.coupling_beam_basis({}, "elastic", dict(wall, shells=one_panel)) == ""
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("{}", encoding="utf-8")
    (tmp_path / LB.DATA_FILENAME).write_text(json.dumps(wall), encoding="utf-8")
    assert LB.linear_coupling_beams(tmp_path) == "TBI"
    monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", "OFF")
    assert LB.coupling_beam_basis({}, "elastic", wall) == "" and LB.linear_coupling_beams(tmp_path) == "SHELL"


def test_a_request_for_shells_is_not_taken_as_no_request(monkeypatch):
    """The coupled wall check and the older form can still ask for shells to compare with ETABS."""
    import os

    from components.model.lintel_demand_opensees import _converted_model
    from components.nonlinear_time_history import runner_and_gui as form

    first, *others = form.LINTEL_MODEL_CHOICES
    shells = next(c for c in others if "shell panels" in c.lower())
    assert LB.env_value_for_choice(first) == "TBI" and LB.env_value_for_choice(shells) == "OFF" and LB.env_value_for_choice(None) == ""
    assert "Nothing is converted" in LB.preview_text(shells)
    monkeypatch.delenv("OPENSEES_LINTEL_BEAM_HINGE", raising=False)
    with _converted_model("SHELL"):
        assert os.environ["OPENSEES_LINTEL_BEAM_HINGE"] == "OFF"
    assert "OPENSEES_LINTEL_BEAM_HINGE" not in os.environ
