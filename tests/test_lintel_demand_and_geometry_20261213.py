"""CQC helper, demand-JSON selection, elastic-stage plan, diagonal geometry.

[REF docs/source/components/model/lintel_demand_opensees.py.md]
[REF docs/source/components/sections/lintel_diagonal_geometry.py.md]
"""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.model import lintel_demand_opensees as D, lintel_beam_hinge as LB
from components.sections import lintel_diagonal_geometry as G

DATA = ROOT / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"


class T(unittest.TestCase):
    def test_cqc_single_mode_and_well_separated(self):
        rho = D.cqc_matrix([1.0, 10.0])
        self.assertAlmostEqual(D.cqc_combine([5.0, 0.0], rho), 5.0)
        self.assertAlmostEqual(D.cqc_combine([3.0, 4.0], rho), 5.0, delta=0.05)   # SRSS limit
        close = D.cqc_matrix([1.0, 1.0001])
        self.assertAlmostEqual(D.cqc_combine([3.0, 4.0], close), 7.0, delta=0.05)  # fully correlated: absolute sum

    def test_demand_json_choice(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(LB.demand_json_for_choice("Vu: ETABS spandrel envelope (default)", d), "")
            with self.assertRaises(FileNotFoundError):
                LB.demand_json_for_choice("Vu: OpenSees elastic analysis of the converted model", d)
            (Path(d) / "Lintel_Vu_OpenSees_Elastic.json").write_text("{}")
            with self.assertRaises(ValueError):
                LB.demand_json_for_choice("Vu: OpenSees elastic analysis", d)

    def test_geometry_fits_and_angle_near_assumed(self):
        a, g = G.diagonal_angle_deg(10, 32, 2.0, 1.5, 0.6)
        self.assertTrue(g["fits_across_thickness"])
        self.assertAlmostEqual(a, 33.0, delta=2.0)
        self.assertFalse(G.group_layout(10, 32, 300.0)["rows"] == 1)

    @unittest.skipUnless(DATA.is_file(), "model data JSON not present")
    def test_plan_from_opensees_rows_and_elastic_stage(self):
        data = json.loads(DATA.read_text(encoding="utf-8"))
        objs = json.loads((ROOT / "engineering/model_candidates/lintel_wall_objects.json").read_text())["objects"]
        rows = [dict(object=o["id"], story=o["story"], bay=o["bay"], vu_kN=1000.0 + i) for i, o in enumerate(objs)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.json"; p.write_text(json.dumps(dict(
                **LB.model_identity(DATA.parent), source="OpenSees elastic analysis", geometry=dict(fck_mpa=55.8), lintels=rows,
                modal_mass_gate="PASS_90_PERCENT", effective_modal_mass_ratio={"X": .9, "Y": .91},
                gravity_patterns_removed=True, jamb_connection=LB.JAMB_CONNECTION, basis="TBI", seismic_mass_policy="SOURCE_DISTRIBUTED")))
            with patch.dict(os.environ, OPENSEES_LINTEL_DEMAND_JSON=str(p),
                            OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED"):
                plan = LB.lintel_beam_hinge_plan(data, "TBI", model_dir=DATA.parent)
        r = plan[objs[7]["id"]]
        self.assertAlmostEqual(r["vu_kN"], 1007.0)
        review = r["nbc105_5_5"]
        self.assertAlmostEqual(review["tau_ve_mpa"], 1007. / 900.)
        self.assertTrue(review["diagonals_required"])
        self.assertIsNone(review["asd_mm2"])
        self.assertFalse(review["code_accepted"])
        self.assertEqual(r["demand_source"], "OpenSees elastic analysis")
        e = LB.lintel_beam_hinge_plan(data, "TBI", with_demand=False)
        self.assertIsNone(next(iter(e.values()))["backbone"])
        self.assertIn("NO_HINGE", next(iter(e.values()))["status"])


def test_model_bound_two_diagonal_groups_and_gui(tmp_path, monkeypatch):
    prop = dict(E=3e7, nu=.2, thickness=.6, material="synthetic")
    data = dict(nodes={str(i): [i % 3, 0, 1.5 * (i // 3)] for i in range(6)},
                shells=[dict(object="a", nodes=nodes, properties=prop)
                        for nodes in ([0, 1, 4, 3], [1, 2, 5, 4])])
    (tmp_path / DATA.name).write_text(json.dumps(data))
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("{}")
    objects = tmp_path / "objects.json"
    objects.write_text('{"objects":[{"id":"a","story":"Story1","bay":"W21"}]}')
    monkeypatch.setenv("OPENSEES_LINTEL_OBJECTS_JSON", str(objects))
    monkeypatch.setenv("OPENSEES_LINTEL_SPANDREL_BAY_MAP", '{"S1":"W21"}')
    monkeypatch.setenv("OPENSEES_LINTEL_FY_MPA", "500")
    monkeypatch.setenv("OPENSEES_LINTEL_ALPHA_DEG", "30")
    monkeypatch.setenv("OPENSEES_SEISMIC_MASS_POLICY", "SOURCE_DISTRIBUTED")
    group = dict(bar_count=4, diameter_mm=25., confinement_spacing_mm=100.,
                 development_length_mm=400., anchorage_mm=600.)
    evidence = dict(source="synthetic check", factored_vu_kN=800., tau_ve_mpa=.2,
                    diagonals=[group, dict(group, confinement_spacing_mm=350., anchorage_mm=599.)])
    demand = dict(LB.model_identity(tmp_path), geometry=dict(fck_mpa=45.), basis="TBI",
                  lintels=[dict(object="a", story="Story1", bay="W21", vu_kN=2000.)],
                  modal_mass_gate="PASS_90_PERCENT", effective_modal_mass_ratio={"X": .9, "Y": .91},
                  gravity_patterns_removed=True, jamb_connection=LB.JAMB_CONNECTION, seismic_mass_policy="SOURCE_DISTRIBUTED",
                  nbc105_5_5_evidence={"a": evidence})
    path = tmp_path / LB.DEMAND_FILENAME
    def plan():
        path.write_text(json.dumps(demand))
        return LB.lintel_beam_hinge_plan(data, "TBI", model_dir=tmp_path, demand_path=path)["a"]
    r = plan()
    review = r["nbc105_5_5"]
    assert not review["diagonals_required"] and not review["code_accepted"]
    assert review["asd_mm2"] == pytest.approx(800000 / (1.74 * 500 * .5))
    assert review["candidate_asd_mm2"] == pytest.approx(2000000 / (1.74 * 500 * .5))
    assert review["diagonals"][0]["violations"] == []
    assert review["diagonals"][1]["violations"] == ["CONFINEMENT_SPACING_EXCEEDED", "INSUFFICIENT_WALL_ANCHORAGE"]
    assert "Detailing discrepancies in 1 beam" in LB.preview_text("Coupling beam TBI", str(path), "OpenSees")
    evidence["tau_ve_mpa"] = True
    with pytest.raises(ValueError, match="tau_ve"):
        plan()
    evidence["tau_ve_mpa"] = .2
    demand["geometry"]["ln_m"] = 1.
    with pytest.raises(ValueError, match="geometry"):
        plan()
    demand["model_data_sha256"] = "stale"
    with pytest.raises(ValueError, match="model_data_sha256 mismatch"):
        plan()


def _header(*thicknesses, material="M45"):
    """One coupling beam of two shell panels for each thickness, 2 m long and 1.5 m deep."""
    nodes, shells = {}, []
    for k, t in enumerate(thicknesses):
        at = 6 * k
        nodes.update({str(at + 2 * i + j + 1): [1. * i, 5. * k, 1.5 * j] for i in range(3) for j in range(2)})
        shells += [dict(object=str(k + 1), category="SHEAR WALL", nodes=[at + n + 2 * i for n in (1, 3, 4, 2)],
                        properties=dict(thickness=t, material=material)) for i in range(2)]
    return dict(nodes=nodes, shells=shells)


def test_coupling_beam_size_and_concrete_come_from_the_model():
    assert D.lintel_geometry(_header(.5), ["1"]) == dict(ln_m=2., depth_m=1.5, tw_m=.5, fck_mpa=45.)
    assert D.lintel_geometry(_header(.6, material="M70"), ["1"])["fck_mpa"] == 70.
    # Sizes that change over the height are read from each beam later, so no single value is written.
    assert D.lintel_geometry(_header(.5, .6), ["1", "2"]) == dict(ln_m=2., depth_m=1.5, fck_mpa=45.)
    with pytest.raises(ValueError, match="no shell"):
        D.lintel_geometry(_header(.5), ["1", "9"])


def test_no_gravity_in_horizontal_modal_shear(tmp_path, monkeypatch):
    """Uncoupled vertical spring under 12 kN gravity must see zero horizontal RSA shear."""
    ops = pytest.importorskip("openseespy.opensees")
    from components.model import assembly
    from components.shared import eigen_solver

    def build(folder, *, element_map_output, **kwargs):
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n in (1, 2):
            ops.node(n, 0., 0., 0.)
        ops.fix(1, 1, 1, 1, 1, 1, 1)
        ops.fix(2, 0, 0, 0, 1, 1, 1)
        ops.mass(2, 1, 1, 1, 0, 0, 0)
        for i in range(1, 4):
            ops.uniaxialMaterial("Elastic", i, i * 100.)
        ops.element("zeroLength", 9000001, 1, 2, "-mat", 1, 2, 3, "-dir", 1, 2, 3)
        ops.timeSeries("Linear", 700001)
        ops.pattern("Plain", 700001, 700001)
        ops.load(2, 0, 0, -12, 0, 0, 0)
        element_map_output.write_text('{"AREA:1":[9000001]}')
        return dict(lintel_hinge_tags={"1": 9000001}, gravity_support_strategy="PHYSICAL_32",
                    seismic_mass_policy="SOURCE_DISTRIBUTED", model_config_sha256="test")

    monkeypatch.setattr(assembly, "build_complete_model", build)
    monkeypatch.setattr(eigen_solver, "solve_eigen", lambda ops, n: ops.eigen("-fullGenLapack", n))
    monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", "OFF")
    objects = tmp_path / "objects.json"
    objects.write_text('{"objects":[{"id":"1","story":"Story1","bay":"W21"}]}')
    monkeypatch.setenv("OPENSEES_LINTEL_OBJECTS_JSON", str(objects))
    (tmp_path / DATA.name).write_text(json.dumps(_header(.5)))
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("{}")
    cfg = dict(soil="C", Z=.3, I=1, rmu=3, omegau=1.5, omegas=1, limit_state="ULS")
    try:
        calls, analyze = [], ops.analyze
        monkeypatch.setattr(ops, "analyze", lambda n: calls.append(n) or analyze(n))
        result = D.run_lintel_demand(tmp_path, cfg, nmodes=2)
        assert calls == [1, 1]  # one elastic solve per mode for both horizontal directions
        assert result["lintels"][0]["vu_kN"] == 0.0
        assert result["modal_mass_gate"] == "PASS_90_PERCENT"
        assert result["geometry"] == dict(ln_m=2., depth_m=1.5, tw_m=.5, fck_mpa=45.)
        assert os.environ["OPENSEES_LINTEL_BEAM_HINGE"] == "OFF"
    finally:
        ops.wipe()


def test_signed_modal_factors_keep_both_directions():
    assert D._modal_scale({"X": -2., "Y": 4.}) == (4., {"X": -.5, "Y": 1.})
    assert D._modal_scale({"X": -1., "Y": 0.}) == (-1., {"X": 1., "Y": 0.})
    assert D._modal_scale({"X": 0., "Y": 0.}) == (0., {"X": 0., "Y": 0.})


def test_invalid_overrides_never_fall_back_to_etabs(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENSEES_LINTEL_DEMAND_JSON", str(tmp_path / "missing.json"))
    with pytest.raises(FileNotFoundError):
        LB.lintel_beam_hinge_plan({}, "TBI")


def test_no_silent_duplicate_etabs_rows(monkeypatch, tmp_path):
    demand = json.loads((ROOT / "engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json").read_text())
    demand["lintels"].append(demand["lintels"][0])
    path = tmp_path / "ambiguous.json"
    path.write_text(json.dumps(demand))
    monkeypatch.setenv("OPENSEES_LINTEL_DEMAND_JSON", str(path))
    with pytest.raises(ValueError, match="duplicate"):
        LB.lintel_beam_hinge_plan(json.loads(DATA.read_bytes()), "TBI")


def test_cqc_uses_shared_damping_limit():
    with pytest.raises(ValueError, match="damping"):
        D.cqc_matrix([1., 2.], .06)


def test_mass_gate_is_not_just_a_label():
    for ratios in ({"X": .89999, "Y": .99}, {"X": .95}, {"X": .9, "Y": float("nan")}):
        with pytest.raises(ValueError, match="90%"):
            LB.validate_modal_demand(dict(jamb_connection=LB.JAMB_CONNECTION, modal_mass_gate="PASS_90_PERCENT", effective_modal_mass_ratio=ratios))


def test_gui_passes_actual_run_choices(monkeypatch):
    from unittest.mock import Mock
    from components.nonlinear_time_history import runner_and_gui as gui
    window = gui.NonlinearTimeHistoryGUI.__new__(gui.NonlinearTimeHistoryGUI)
    window.running = False
    window.x_record_paths = []
    window.peer_pairs = []
    for name, value in dict(execute=True, motion_mode=gui.LTH_X_ONLY_MODE, lintel_model=gui.LINTEL_MODEL_CHOICES[2],
                            lintel_demand=gui.LINTEL_DEMAND_CHOICES[0], support_case="PHYSICAL_32",
                            seismic_mass_policy="STORY_LUMPED_NBC", ls="ULS", lintel_spectrum="").items():
        var = Mock()
        var.get.return_value = value
        setattr(window, name, var)
    for name in "manifest p1 p2 t1x tnx model python model_length_unit stories readiness output trial_duration damping linear_solver t1y tny nmodes torsion x_scale pair_scale require_storey13_fvd damping_model strict_tolerance damping_five_percent".split():
        var = Mock()
        var.get.return_value = "1"
        setattr(window, name, var)
    seen = {}
    class ReachedPreflight(BaseException):
        pass
    def capture(values):
        seen.update(values)
        raise ReachedPreflight()
    monkeypatch.setattr(gui, "_read_inputs", capture)
    with pytest.raises(ReachedPreflight):
        window._run()
    assert seen["lintel_model"] == gui.LINTEL_MODEL_CHOICES[2]
    assert seen["lintel_demand_source"] == gui.LINTEL_DEMAND_CHOICES[0]
    assert seen["seismic_mass_policy"] == "STORY_LUMPED_NBC"
    assert seen["support_case"] == "PHYSICAL_32"


def test_etabs_crosscheck_by_story_and_bay():
    rows = [dict(object=oid, story=o["story"], bay=o["bay"], vu_kN=1000.)
            for oid, o in reversed(list(LB.lintel_objects().items()))]
    source = dict(n_storeys=25, outrigger_storeys=[13], cap_truss_storeys=[25])
    for case in ({}, {**source, "outrigger_storeys": [23]}, {**source, "cap_truss_storeys": []}):
        skipped = LB.compare_etabs_envelope(rows, identity=case)
        assert skipped["matched"] == 0 and skipped["status"] == "ETABS_MODEL_MISMATCH"
        assert all("delta_kN" not in r and "etabs_vu_kN" not in r for r in rows)
    comparison = LB.compare_etabs_envelope(rows, identity=source)
    assert comparison["range_kN"] == [466.3, 3342.7]
    assert comparison["matched"] == 100
    assert next(r for r in rows if r["story"] == "Story1" and r["bay"] == "W21")["etabs_vu_kN"] == 2635.3


def test_missing_objects_override_rejected_by_both_options(tmp_path, monkeypatch):
    from components.model.assembly import lintel_elastic_candidate_factors
    monkeypatch.setenv("OPENSEES_LINTEL_OBJECTS_JSON", str(tmp_path / "missing.json"))
    monkeypatch.setenv("OPENSEES_LINTEL_ELASTIC_FACTOR", ".15")
    with pytest.raises(FileNotFoundError):
        lintel_elastic_candidate_factors()
    with pytest.raises(FileNotFoundError):
        LB.lintel_objects()


def test_output_and_input_cannot_be_same(tmp_path):
    data = tmp_path / DATA.name
    data.write_text("{}")
    with pytest.raises(ValueError, match="output"):
        D.run_lintel_demand(tmp_path, {}, output_json=data)
    assert data.read_text() == "{}"


def test_result_identity_and_axis_checks(tmp_path):
    (tmp_path / DATA.name).write_text("{}")
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("{}")
    context = dict(model_dir=tmp_path, basis="TBI", support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED",
                   limit_state="ULS")
    result = dict(LB.model_identity(tmp_path), basis="TBI", support_case="PHYSICAL_32",
                  seismic_mass_policy="SOURCE_DISTRIBUTED", spectrum_config={"limit_state": "ULS"},
                  gravity_patterns_removed=True, jamb_connection=LB.JAMB_CONNECTION, effective_modal_mass_ratio={"X": .9, "Y": .92},
                  modal_mass_gate="PASS_90_PERCENT")
    LB.validate_modal_demand(result, **context)
    for key, value in [("gravity_patterns_removed", False), ("jamb_connection", None), ("basis", "NAISH"), ("support_case", "SOURCE_76"),
                       ("model_data_sha256", "stale"), ("model_config_sha256", "stale"),
                       ("spectrum_config", {"limit_state":"SLS"}), ("seismic_mass_policy", "STORY_LUMPED_NBC"),
                       ("effective_modal_mass_ratio", {"X": True, "Y": .91})]:
        with pytest.raises(ValueError):
            LB.validate_modal_demand({**result, key: value}, **context)


def test_spectrum_validation_and_stale_selection(tmp_path):
    cfg = dict(soil="C", Z=.3, I=1, omegas=1, limit_state="SLS")
    assert D.spectrum_inputs(cfg)["damping"] == .05
    for bad in ({"Z": 0}, {"I": True}, {"damping": .06}, {"limit_state": "ULS"}, {"soil": "unknown"}):
        with pytest.raises(ValueError):
            D.spectrum_inputs({**cfg, **bad})
    spectrum = tmp_path / "spectrum.json"
    spectrum.write_text(json.dumps({**cfg, "Z": .4}))
    result = dict(spectrum_config=D.spectrum_inputs(cfg), modal_mass_gate="PASS_90_PERCENT",
                  gravity_patterns_removed=True, jamb_connection=LB.JAMB_CONNECTION, effective_modal_mass_ratio={"X": .9, "Y": .92})
    with pytest.raises(ValueError, match="spectrum mismatch"):
        LB.validate_modal_demand(result, spectrum=spectrum)


if __name__ == "__main__":
    unittest.main()


def test_flagged_etabs_reference_cannot_size_a_hinge(monkeypatch):
    from components.model import input_identity as source
    case = dict(outrigger_storeys=[13], cap_truss_storeys=[25], n_storeys=25)
    monkeypatch.setattr(source, "input_identity", lambda _: case)
    with pytest.raises(ValueError, match="combination"):
        LB.lintel_beam_hinge_plan({}, "TBI")
    assert LB.compare_etabs_envelope([], identity=case)["status"] == "ETABS_COMBINATION_REVIEW_REQUIRED"
