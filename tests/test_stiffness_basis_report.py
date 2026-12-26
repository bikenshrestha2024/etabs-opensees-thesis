"""How the stiffness is calculated: member factors against small OpenSees models, and the Excel and Word report.

[REF docs/source/tests/test_stiffness_basis_report.py.md]
"""
import csv
import json
import math
from pathlib import Path

import pytest

from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as TABLE
from components.validation import stiffness_basis_report as report

E, NU = 33_541_019.66, .2
MASS, HEIGHT = 1000., 3.8


def _model(folder, floors=5, brace=True):
    """A made-up case: one bay, one member of each kind, and a floor mass at every storey."""
    nodes, frames, shells, masses, diaphragms = {}, [], [], {}, []
    for s in range(floors + 1):
        for k, (x, y) in enumerate(((0., 0.), (6., 0.), (6., 6.), (0., 6.))):
            nodes[str(10 * s + k)] = [x, y, HEIGHT * s]
            if s:
                masses[str(10 * s + k)] = MASS / 4
        if s:
            diaphragms.append(dict(storey_number=s, master_tag=900 + s, master_xyz=[3., 3., HEIGHT * s], slave_node_tags=[10 * s + k for k in range(4)]))

    def frame(category, section, i, j, b, h, **more):
        rect = dict(A=b * h, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=report.rectangle_torsion(b, h), E=E, G=E / 2.4, section=section)
        frames.append(dict(object=str(len(frames) + 1), category=category, nodes=[i, j], properties=rect | more))

    for s in range(1, floors + 1):
        frame("COLUMN", "Col 1100*1100", 10 * (s - 1), 10 * s, 1.1, 1.1)
        frame("BEAM", "Beam 480*1000", 10 * s, 10 * s + 1, .48, 1.)
        shells += [dict(object=f"W{s}", category="SHEAR WALL", nodes=[10 * s - 8, 10 * s - 7, 10 * s + 3, 10 * s + 2],
                        properties=dict(property="Wall 600", material="M45", thickness=.6, E=E, nu=NU)),
                   dict(object=f"S{s}", category="FLOOR", nodes=[10 * s + k for k in range(4)],
                        properties=dict(property="Slab 0.14 m", material="M45", thickness=.14, E=E, nu=NU))]
    if brace:
        frames.append(dict(object="B1", category="BRACE", nodes=[20, 31], hinged_brace=True, properties=dict(
            section="400*400*16 SHS", A=.024576, Iy=.000605, Iz=.000605, J=.000906, E=2.1e8, G=2.1e8 / 2.6)))
    folder.mkdir(parents=True)
    data = dict(nodes=nodes, frames=frames, shells=shells, nodal_mass=masses, diaphragms=diaphragms, base_z_m=0.)
    (folder / report.DATA).write_text(json.dumps(data), encoding="utf-8")
    (folder / report.CONFIG).write_text(json.dumps(dict(
        slab_bending_factor=.25, slab_bending_factor_sls=.35, wall_flexural_stiffness_basis="NBC_TABLE_3_1_CRACKED",
        core_trial=dict(beam_shell_objects=["W1"], compatibility_candidates=["2"]))), encoding="utf-8")
    return folder


def _responses(path, stiffness, state="ULS", exponent=1., sha=None):
    """The table of launcher 41 for given storey stiffness, loaded by 1 % of the weight."""
    path.mkdir(parents=True)
    n = len(stiffness)
    heights = [HEIGHT * (s + 1) for s in range(n)]
    base = .01 * n * MASS * report.G
    total = sum(h ** exponent for h in heights)
    forces = [base * h ** exponent / total for h in heights]
    with (path / report.RESPONSES).open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.DictWriter(stream, ["limit_state", "axis", "storey", "master_displacement_m", "interstorey_displacement_m",
                                      "story_stiffness_kN_per_m", "reference_story_shear_kN"])
        out.writeheader()
        for axis in "XY":
            u = 0.
            for s, k in enumerate(stiffness):
                shear = sum(forces[s:])
                u += shear / k
                out.writerow(dict(limit_state=state, axis=axis, storey=s + 1, master_displacement_m=u, interstorey_displacement_m=shear / k,
                                  story_stiffness_kN_per_m=k, reference_story_shear_kN=shear))
    if sha:
        (path / report.REVIEW).write_text(json.dumps(dict(model_sha256=sha)), encoding="utf-8")
    return path


@pytest.fixture
def case(tmp_path):
    folder = _model(tmp_path / "M3")
    return report.read_case("M3", folder, [_responses(tmp_path / "review", [9e6, 5e6, 3.55e6, 5e6, 2e6])])


# --- the factors against OpenSees ---------------------------------------------------------------------------------------------

def _shell_strip(modulus, thickness, direction, length=4., width=1., panels=8):
    """Tip stiffness of a cantilever strip of ShellMITC4, along the strip or across its plane."""
    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for i in range(panels + 1):
        for j in range(2):
            ops.node(2 * i + j + 1, length * i / panels, width * j, 0.)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.fix(2, 1, 1, 1, 1, 1, 1)
    ops.section("ElasticMembranePlateSection", 1, modulus, NU, thickness, 0.)
    for i in range(panels):
        a = 2 * i + 1
        ops.element("ShellMITC4", i + 1, a, a + 2, a + 3, a + 1, 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    tip = (2 * panels + 1, 2 * panels + 2)
    for n in tip:
        ops.load(n, *(.5 if k == direction else 0. for k in range(6)))
    ops.system("UmfPack")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    moved = sum(ops.nodeDisp(n, direction + 1) for n in tip) / 2
    ops.wipe()
    return 1 / moved


@pytest.mark.parametrize("state,factor", [("ULS", .25), ("SLS", .35)])
def test_the_slab_loses_bending_stiffness_but_no_stiffness_in_its_plane(state, factor):
    modulus, thickness = report.slab_input(E, .14, factor)
    assert thickness == pytest.approx(.14 * math.sqrt(factor))
    assert _shell_strip(modulus, thickness, 2) / _shell_strip(E, .14, 2) == pytest.approx(factor, rel=2e-3)     # transverse shear keeps its gross value
    assert _shell_strip(modulus, thickness, 0) / _shell_strip(E, .14, 0) == pytest.approx(1., rel=1e-9)


def test_the_wall_factor_reduces_every_stiffness_of_the_wall():
    factor = TABLE["wall_cracked"][0]
    for direction in (0, 1, 2):     # length, in-plane bending with shear, out-of-plane bending
        assert _shell_strip(factor * E, .6, direction) / _shell_strip(E, .6, direction) == pytest.approx(.5, rel=1e-9)


def test_a_brace_adds_only_the_horizontal_part_of_its_axial_stiffness():
    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    ops.model("basic", "-ndm", 2, "-ndf", 2)
    ops.node(1, 0., 0.)
    ops.node(2, 3., 3.8)
    ops.fix(1, 1, 1)
    ops.fix(2, 0, 1)
    ops.uniaxialMaterial("Elastic", 1, 2.1e8)
    ops.element("Truss", 1, 1, 2, .024576, 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1., 0.)
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    measured = 1 / ops.nodeDisp(2, 1)
    ops.wipe()
    assert report.brace_stiffness(2.1e8, .024576, math.hypot(3., 3.8), 3.) == pytest.approx(measured, rel=1e-9)


# --- what the model holds -----------------------------------------------------------------------------------------------------

def test_the_members_are_read_from_the_model_with_their_code_factors(case):
    rows = {r["kind"]: r for r in case["members"]}
    assert rows["Beam"]["factors"] == TABLE["beam"] and rows["Column"]["factors"] == TABLE["column"]
    assert rows["Beam"]["count"] == 5 and rows["Beam"]["size"] == (.48, 1.)
    assert rows["Steel brace"]["factors"] == (1., 1.) and rows["Steel brace"]["size"] == (.4, .4, .016)
    shells = {r["kind"]: r for r in case["shells"]}
    assert shells["Shear wall"]["factors"] == TABLE["wall_cracked"] and shells["Shear wall"]["count"] == 4
    assert not any("Coupling" in kind for kind in shells), "the coupling beams are beam elements, not wall panels"
    beam, = case["coupling_beams"]                       # the made-up panel is 6 m long, 3.8 m deep and 0.6 m thick
    assert (beam["width"], beam["depth"], beam["span"], beam["count"]) == (.6, pytest.approx(3.8), pytest.approx(6.), 1)
    assert beam["bending"] == pytest.approx(.07 * 6 / 3.8) and beam["shear"] == .4
    assert shells["Slab"]["factors"] == (.25, .35) and shells["Slab"]["in_plane"] == (1., 1.)
    assert case["torsion_beams"] == 1


def test_an_older_model_reports_the_beam_elements_it_is_built_with(monkeypatch):
    """A model without the settings of the size study gets beam elements from its mesh. The report must say the same."""
    from components.model.lintel_beam_hinge import lintel_objects

    monkeypatch.delenv("OPENSEES_LINTEL_BEAM_HINGE", raising=False)
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json").read_text(encoding="utf-8-sig"))
    cfg = dict(slab_bending_factor=.25)
    beams, kinds = report._coupling_beams(data, cfg), {r["kind"] for r in report._shells(data, cfg)}
    assert sum(b["count"] for b in beams) == len(lintel_objects()) == 100 and kinds == {"Slab", "Shear wall"}
    monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", "OFF")
    assert not report._coupling_beams(data, cfg)


def test_beam_stiffness_of_the_report_is_the_one_opensees_gives():
    """2.0 m x 1.5 m x 0.6 m: end shear for 1 m relative movement of two fixed ends."""
    ops = pytest.importorskip("openseespy.opensees")
    from components.sections.coupling_beam_hinge import stiffness_factors

    bending, shear = stiffness_factors(2. / 1.5)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0., 0., 0.)
    ops.node(2, 2., 0., 0.)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 1, 1, 0, 1, 1, 1)
    ops.geomTransf("Linear", 1, 0., 0., 1.)
    area, inertia = .6 * 1.5, .6 * 1.5 ** 3 / 12
    ops.element("ElasticTimoshenkoBeam", 1, 1, 2, E, E / 2.4, area, 1e-3 * area, bending * inertia, 1.5 * .6 ** 3 / 12, 5 / 6 * area, shear * 2.4 * area, 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 0., 0., 1., 0., 0., 0.)
    ops.system("BandGeneral")
    ops.numberer("Plain")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    measured = 1 / ops.nodeDisp(2, 3)
    ops.wipe()
    assert report.coupling_beam_stiffness(E, .6, 1.5, 2.) == pytest.approx(measured, rel=1e-9)


def test_the_load_shape_is_found_again_from_the_storey_shear(tmp_path):
    folder = _model(tmp_path / "M0", brace=False)
    for exponent in (1., 1.72):
        found = report.read_case("M0", folder, [_responses(tmp_path / f"r{exponent}", [5e6] * 5, exponent=exponent)])
        assert found["profiles"][0]["exponent"] == pytest.approx(exponent, abs=1e-9)
        assert found["profiles"][0]["base_ratio"] == pytest.approx(.01)


def test_results_of_another_model_are_refused(tmp_path):
    folder = _model(tmp_path / "M3")
    with pytest.raises(ValueError, match="another model"):
        report.read_case("M3", folder, [_responses(tmp_path / "old", [5e6] * 5, sha="0" * 64)])
    with pytest.raises(ValueError, match="storeys"):
        report.read_case("M3", folder, [_responses(tmp_path / "short", [5e6] * 4)])


def test_the_narrowest_storey_is_named_with_both_code_ratios(case):
    line = next(r for r in report.lowest([case]) if r["axis"] == "X")
    assert (line["storey"], line["ratio"]) == (3, pytest.approx(.71))
    assert line["storey_mean"] == 2 and line["ratio_mean"] == pytest.approx(5e6 / ((3.55e6 + 5e6 + 2e6) / 3))
    assert line["status"] == "NOT SOFT"


# --- the files ----------------------------------------------------------------------------------------------------------------

def test_the_workbook_calculates_the_stiffness_with_formulas(case, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("xlsxwriter")
    files = {p.name: p for p in report.publish([case], tmp_path / "out")}
    book = openpyxl.load_workbook(files[report.WORKBOOK])
    values = openpyxl.load_workbook(files[report.WORKBOOK], data_only=True)
    sheet = book["Storey stiffness"]
    head = {c.value: c.column for c in sheet[report.HEAD]}
    first = report.HEAD + 1
    wanted = {"Storey movement δ (m)", "Stiffness K = V/δ (kN/m)", "K / K above", "K / mean of three above", "Result"}
    assert wanted <= set(head)
    for name in wanted:
        assert str(sheet.cell(first, head[name]).value).startswith("="), name
    saved = [values["Storey stiffness"].cell(first + s, head["Stiffness K = V/δ (kN/m)"]).value for s in range(5)]
    assert saved == pytest.approx([9e6, 5e6, 3.55e6, 5e6, 2e6])
    assert sum(cell.comment is not None for ws in book for row in ws.iter_rows() for cell in row) >= 10
    errors = [c.value for ws in values for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]
    assert not errors


def test_every_source_has_title_author_and_place():
    for row in report.SOURCES:
        assert row["title"] and row["authors"] and row["place"] and row["used_for"], row
        assert row["doi"] or row["link"] or row["kind"] == "Code", row
    nbc = [r for r in report.SOURCES if r["title"].startswith("NBC 105:2025")]
    assert len(nbc) >= 6 and all("printed p" in r["place"] and "§" in r["place"] for r in nbc)


def test_the_word_report_explains_the_answer_with_comments_and_sources(case, tmp_path):
    docx = pytest.importorskip("docx")
    files = {p.name: p for p in report.publish([case], tmp_path / "out")}
    document = docx.Document(str(files[report.REPORT]))
    text = "\n".join(p.text for p in document.paragraphs) + "\n".join(c.text for t in document.tables for row in t.rows for c in row.cells)
    for piece in ("K = V / δ", "Table 3-1, printed p. 19", "IS 16700:2023", "§5.4.1.2", "not a design approval"):
        assert piece in text, piece
    assert len(list(document.comments)) >= 5
    assert "mesh point" not in text and "44 " not in text


def test_a_second_load_is_compared_when_the_static_results_are_given(tmp_path):
    folder, review = _model(tmp_path / "M3"), _responses(tmp_path / "review", [5e6] * 5)
    path = tmp_path / "ESM_Drift_and_PDelta.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["case", "axis", "storey", "master_pdelta_mm", "storey_shear_kN"])
        for axis in "XY":
            for sign, shift in (("plus", .5), ("minus", -.5)):
                for s in range(1, 6):
                    out.writerow([f"ESM_ULS_E_{axis}_POS_PARALLEL_{axis}E{sign}", axis, s, 2. * s + shift * s, 1000. * (6 - s)])
                    out.writerow([f"ESM_ULS_E_{axis}_NEG_PARALLEL_{axis}E{sign}", axis, s, -2. * s, 1000. * (6 - s)])
    case = report.read_case("M3", folder, [review], static=path)
    second = [p for p in case["profiles"] if p["load"] == report.STATIC]
    assert [r["K"] for r in second[0]["rows"]] == pytest.approx([1000. * (6 - s) / .002 for s in range(1, 6)])


def test_the_report_says_so_when_the_two_loads_disagree():
    def profile(load, status):
        return dict(load=load, state="ULS", axis="X", rows=[dict(storey=1, K=1., ratio=1., ratio_mean=1., status=status), dict(storey=2, K=1., ratio=None, ratio_mean=None, status="TOP STOREY")])

    agree = dict(name="M0", profiles=[profile(report.REFERENCE, "NOT SOFT"), profile(report.STATIC, "NOT SOFT")])
    differ = dict(name="M3", profiles=[profile(report.REFERENCE, "NOT SOFT"), profile(report.STATIC, "SOFT")])
    assert report.compare_loads([agree]) == "At ULS, both loads give the same result."
    assert report.compare_loads([agree, differ]) == "The two loads give a different result for M3 ULS X. Review it before using the table."


def test_launcher_41_writes_the_explanation_beside_the_screen(tmp_path, monkeypatch):
    import importlib.util
    from components.validation import irregularity_review

    folder = _model(tmp_path / "M3")

    def review(source, target, states):
        rows = list(csv.DictReader((_responses(Path(target), [9e6, 5e6, 4e6, 5e6, 2e6]) / report.RESPONSES).open(encoding="utf-8-sig")))
        return dict(responses=rows, model_sha256="")

    monkeypatch.setattr(irregularity_review, "run_model_review", review)
    spec = importlib.util.spec_from_file_location("launcher41", Path(report.__file__).parents[2] / "41_STOREY_STIFFNESS.py")
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    assert launcher.main(["--export", str(folder), "--states", "ULS", "--out", str(tmp_path / "out")]) == 0
    assert {report.WORKBOOK, report.REPORT} <= {p.name for p in (tmp_path / "out").iterdir()}


def test_a_case_without_a_saved_period_says_which_load_shape_was_used():
    from components.validation.irregularity_review import load_shape

    assert load_shape(dict(workbook_adopted_tx=1.9), "X") == (pytest.approx(1.7), 1.9, "NBC 105:2025 §6.3 with the saved period")
    exponent, period, source = load_shape({}, "Y")
    assert (exponent, period) == (1., None) and "straight line" in source
