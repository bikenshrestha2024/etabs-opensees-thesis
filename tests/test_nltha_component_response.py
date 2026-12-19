"""Accepted component histories preserve source roles and native response bases."""
import csv
from types import SimpleNamespace

import pytest

from components.nonlinear_time_history import component_response as response
from components.nonlinear_time_history.pilot_recording import pilot_component_targets


def test_force_displacement_reversal_checks_overlap_away_from_zero_stroke():
    result = response.force_displacement_reversals([(1., 2.), (2., 4.), (3., 6.), (1.5, 4.)])
    assert result["stroke_reversals"] == 1
    assert result["matched_reversals"] == 1
    assert result["max_branch_gap_kN"] == pytest.approx(1.)
    assert result["gap_displacement_m"] == pytest.approx(1.5)


def test_force_displacement_reversal_distinguishes_elastic_retrace_and_no_reversal():
    outward = [(0., 0.), (1., 2.), (2., 4.), (2., 4.)]
    assert response.force_displacement_reversals(outward)["max_branch_gap_kN"] is None
    elastic = response.force_displacement_reversals(outward + [(1.5, 3.), (0., 0.)])
    assert elastic["matched_reversals"] == 1
    assert elastic["max_branch_gap_kN"] == 0.
    with pytest.raises(ValueError, match="finite"):
        response.force_displacement_reversals([(0., 0.), (1., float("nan"))])


def test_selects_explicit_brace_roles_without_guessing_from_storey():
    frames = [{"object": name, "category": category, "nodes": [1, 2]}
              for name, category in (("B", "BEAM"), ("C", "COLUMN"), ("91", "BRACE"),
                                     ("92", "BRACE"), ("93", "BRACE"), ("94", "BRACE"),
                                     ("95", "BRACE"))]
    shells = [{"object": "91", "category": "SHEAR WALL", "nodes": [1, 2, 3, 4]}]
    targets = response.select_components({"frames": frames, "shells": shells},
                                         {"91": "CO", "92": "BT", "93": "CT"},
                                         mode="representative", device_tags={100006})
    assert [(t["category"], t["element_tag"]) for t in targets] == [
        ("BEAM", 100001), ("COLUMN", 100002), ("CONVENTIONAL OUTRIGGER", 100003),
        ("BELT TRUSS", 100004), ("CAP TRUSS", 100005), ("BRACE", 100007), ("SHEAR WALL", 100008)]
    assert [(t["source_namespace"], t["source_object"]) for t in targets if t["source_object"] == "91"] == [
        ("FRAME", "91"), ("AREA", "91")]
    with pytest.raises(ValueError, match="absent"):
        response.select_components({"frames": frames, "shells": shells}, {"missing": "CO"},
                                   mode="representative")


def test_pilot_tracks_native_wall_children_and_excludes_coupling_replacement_and_fvd():
    frames = [{"object": "B", "category": "BEAM", "nodes": [1, 2]},
              {"object": "FVD", "category": "BRACE", "nodes": [1, 2]}]
    shells = [{"object": obj, "category": "SHEAR WALL", "nodes": [1, 2, 3, 4]}
              for obj in ("474", "405", "419")]
    model = {"frames": frames, "shells": shells, "base_z_m": 0.}
    connectivity = {81: [1, 2], 82: [1, 2], 90: [3, 4], 91: [5, 6],
                    111925: [10, 11, 12, 13], 9501771: [12, 13, 14, 1],
                    112125: [15, 16, 17, 18]}
    types = {90: "ZeroLength", 91: "ElasticTimoshenkoBeam3d"}
    ops = SimpleNamespace(getEleTags=lambda: list(connectivity), eleNodes=connectivity.__getitem__,
                          nodeCoord=lambda n: (0., 0., float(n not in (10, 11))),
                          eleType=lambda e: types.get(e, "ShellMITC4"))
    trace = {"FRAME:B": [81], "FRAME:FVD": [82], "AREA:474": [90, 91],
             "AREA:405": [111925, 9501771], "AREA:419": [112125]}
    plan = {"links": [{"nodes": [1, 2]}]}
    targets = pilot_component_targets(ops, model, plan, {}, {82}, trace)
    assert [(row["element_tag"], row["source_object"], row["nodes"], row["identity_basis"])
            for row in targets] == [
        (81, "B", [1, 2], "ASSEMBLED_ELEMENT_MAP"),
        (111925, "405", [10, 11, 12, 13], "ASSEMBLED_ELEMENT_MAP"),
        (9501771, "405", [12, 13, 14, 1], "ASSEMBLED_ELEMENT_MAP"),
    ]
    with pytest.raises(ValueError, match="duplicate native component"):
        pilot_component_targets(ops, model, plan, {}, {82}, dict(trace, **{"AREA:419": [111925]}))


class Domain:
    moved = False

    def nodeDisp(self, tag):
        return (0.01 * tag if self.moved else 0.0, 0.0, 0.0)

    def eleResponse(self, tag, *channel):
        del tag
        return {
            ("globalForce",): [3, 0, 10, 0, 4, 0, 5, 0, 20, 0, 6, 0] + [0] * 12,
            ("ShearDef",): [0.006],
            ("Curvature",): [0.002],
            ("localForce",): list(range(1, 13)),
            ("axialForce",): [8.0],
            ("section", 1, "force"): [100, 20, 30],
            ("section", 1, "deformation"): [0.0005, 0.002, 0.003],
        }.get(channel, [])


def test_committed_frame_and_wall_results_and_envelopes(tmp_path):
    data = {"frames": [{"object": "B", "category": "BEAM", "nodes": [1, 2]}],
            "shells": [{"object": "W", "category": "SHEAR WALL", "nodes": [1, 2, 3, 4]}],
            "nodes": {"1": [0, 0, 0], "2": [2, 0, 0], "3": [2, 0, 3], "4": [0, 0, 3]}}
    ops = Domain()
    targets = response.select_components(data, {}, mode="all")
    with response.record_components(tmp_path, ops, data, targets) as accepted:
        accepted(0.0)
        ops.moved = True
        accepted(0.125)
    with (tmp_path / "Component_Accepted_History.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4
    beam, wall = rows[-2:]
    assert (float(beam["axial_extension_m"]), float(beam["frame_I_Vy_kN"])) == (0.01, 2.0)
    assert beam["section_1_force_native"] == "[100.0,20.0,30.0]"
    assert (float(wall["wall_bottom_Fx_kN"]), float(wall["wall_bottom_My_kNm"])) == (8.0, 0.0)
    assert float(wall["wall_UX_top_minus_bottom_m"]) == pytest.approx(0.02)
    assert wall["wall_shear_deformation_native"] == "[0.006]"
    assert wall["frame_I_Vy_kN"] == ""
    with (tmp_path / "Component_Response_Envelopes.csv").open(encoding="utf-8-sig") as stream:
        envelopes = {(entry["source_object"], entry["channel"]): entry for entry in csv.DictReader(stream)}
    assert float(envelopes[("B", "axial_extension_m")]["max_time_s"]) == 0.125


def test_plots_synchronized_accepted_component_curves(tmp_path):
    pytest.importorskip("matplotlib")
    history = tmp_path / "Component_Accepted_History.csv"
    history.write_text(
        "element_tag,source_object,category,axial_extension_m,axial_force_tension_positive_kN\n"
        "100010,A,BRACE,0,0\n100010,A,BRACE,0.001,8\n100010,A,BRACE,0,1\n",
        encoding="utf-8",
    )
    figure = response.plot_component_curves(tmp_path, "XY")
    assert figure.name == "Component_Force_Displacement.png"
    assert figure.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_flexure_pairs_each_native_moment_with_its_own_curvature():
    rows = [
        {"section_1_force_native": "[40, 12, -30, 100]",
         "section_1_deformation_native": "[0.002, -0.125, 0.25, 0.2]"},
        {"section_1_force_native": "[45, -17, 22, 390]",
         "section_1_deformation_native": "[0.003, 0.125, -0.25, 0.3]"},
    ]
    assert response._fiber_bending_lines(rows) == [
        ([(0.0, 0.), (0.25, -29.)], "Local z"),
        ([(0.0, 0.), (-0.5, 52.)], "Local y"),
    ]
    for missing in ("", "[1, 2, 3]", "[1, NaN, 3, 4]"):
        rows[1]["section_1_deformation_native"] = missing
        assert response._fiber_bending_lines(rows) == []


def test_coverage_distinguishes_intermittent_native_actions(tmp_path):
    import json

    class IntermittentDomain(Domain):
        def eleResponse(self, tag, *channel):
            if self.moved and channel == ("localForce",):
                return []
            return super().eleResponse(tag, *channel)

    data = {"frames": [{"object": "B", "category": "BEAM", "nodes": [1, 2]}],
            "shells": [], "nodes": {"1": [0, 0, 0], "2": [2, 0, 0]}}
    ops = IntermittentDomain()
    targets = response.select_components(data, {}, mode="all")
    with response.record_components(tmp_path, ops, data, targets) as accepted:
        accepted(0.0)
        ops.moved = True
        accepted(0.125)
    coverage = json.loads((tmp_path / response.COVERAGE_FILE).read_text(encoding="utf-8"))
    beam, = coverage["components"]
    assert coverage["accepted_samples"] == 2
    assert "frame_I_My_kNm" in beam["recorded_channels"]
    assert "frame_I_My_kNm" not in beam["all_accepted_channels"]
    assert "axial_extension_m" in beam["all_accepted_channels"]
