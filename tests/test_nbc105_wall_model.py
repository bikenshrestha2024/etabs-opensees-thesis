"""[REF NBC105-2025 Annex A §§5.1–5.9 printed pp.76–80] Synthetic geometry and demands."""
import json
import math

import pytest

from components.nbc105 import annex_a_rc_detailing as rc
from components.nonlinear_time_history import wall_boundary_mapping as wm


def test_web_shear_percentage_units_and_minimum():
    kw = dict(thickness_mm=300, wall_length_mm=5000, fck_mpa=25, fy_mpa=500,
              vertical_ratio=.005, horizontal_spacing_mm=200, rectangular=True)
    r = rc.rc_wall_shear_design(factored_shear_kn=2400, **kw)
    assert r["effective_depth_mm"] == 4000
    assert r["shear_stress_mpa"] == 2
    beta = 20 / (6.89 * .5)
    tc = .85 * math.sqrt(20) * (math.sqrt(1+5*beta)-1)/(6*beta)
    assert r["concrete_shear_strength_mpa"] == pytest.approx(tc)
    assert r["required_horizontal_mm2"] == pytest.approx((2400000-tc*300*4000)/(.87*500*20))
    assert rc.rc_wall_shear_design(factored_shear_kn=0, **kw)["required_horizontal_mm2"] == 150
    assert rc.rc_wall_shear_design(factored_shear_kn=3720, **kw)["at_maximum_review"]
    r = rc.rc_wall_shear_design(factored_shear_kn=3721, **kw)
    assert r["redesign_required"] and r["required_horizontal_mm2"] is None
    with pytest.raises(ValueError):
        rc.rc_wall_shear_design(factored_shear_kn=2400, **dict(kw, rectangular=False))


def test_joint_compression_sign_and_boundary_hysteresis():
    kw = dict(gross_area_mm2=1000000, fy_mpa=500, shear_stress_mpa=1.5)
    assert rc.rc_wall_construction_joint(axial_force_kn=-500, **kw)["minimum_vertical_mm2"] == pytest.approx(3680)
    assert rc.rc_wall_construction_joint(axial_force_kn=500, **kw)["minimum_vertical_mm2"] == pytest.approx(1840)
    for bad in (float("nan"), True):
        with pytest.raises(ValueError):
            rc.rc_wall_construction_joint(axial_force_kn=bad, **kw)
    kw = dict(fck_mpa=40, wall_length_mm=6000, longitudinal_ratio=.05, boundary_below=True)
    assert rc.rc_wall_boundary_element_requirement(extreme_compression_mpa=6, **kw)["boundary_required"]
    assert not rc.rc_wall_boundary_element_requirement(extreme_compression_mpa=5.999, **kw)["boundary_required"]


def _mesh():
    data = dict(shells=[], nodes={})
    # Two piers with reverse local axes. Only the centre top panel is a lintel.
    for tag, x, x2, z, z2 in (("a", 2, 0, 0, 2), ("b", 4, 8, 0, 2),
                              ("a", 2, 0, 2, 3), ("h", 4, 2, 2, 3), ("b", 4, 8, 2, 3)):
        ids = []
        for point in ([x, 6, z], [x2, 6, z], [x2, 6, z2], [x, 6, z2]):
            ids.append(len(data["nodes"])+1)
            data["nodes"][str(ids[-1])] = point
        data["shells"].append(dict(category="SHEAR WALL", object=tag, nodes=ids,
                                   properties=dict(property="wall", thickness=.6)))
    return data


def test_pier_tops_do_not_disappear_at_lintel_elevation(tmp_path):
    data = _mesh()
    old = wm.node_derived_manifest(data, "abc")
    assert {p["shell_index"] for p in old["panels"]} == {0, 1, 2, 4}
    m = wm.nbc_boundary_manifest(data, "abc")
    assert {p["shell_index"] for p in m["panels"]} == {0, 1, 2, 4}
    assert m["panels"][0]["boundary_intervals_m"][0] == pytest.approx([0, .4])
    assert m["panels"][0]["boundary_intervals_m"][1] == pytest.approx([1.6, 2])
    path = tmp_path / "m.json"
    path.write_text(json.dumps(m))
    plan = wm.load_boundary_plan(data, "abc", path, 5)
    r = wm.review_nbc_wall_model(data, "abc", boundary_plan=plan)
    assert not r["code_acceptance"] and r["missing_evidence"]
    s = r["summary"]
    assert (s["pier_count"], s["opening_count"], s["short_pier_count"]) == (2, 1, 1)
    assert s["boundary_match_count"] == 2 and s["boundary_required_count"] == 0
    assert r["piers"][0]["boundary_required"] is None
    # A missing upper band must fail even if the base is correctly mapped.
    del plan["mapped_panels"][2]
    assert wm.review_nbc_wall_model(data, "abc", boundary_plan=plan)["summary"]["boundary_match_count"] == 1


def test_model_evidence_and_unknowns():
    data = _mesh()
    r = wm.review_nbc_wall_model(data, "abc", material_basis="PEER_2015_12_SINGLE_SOURCE")
    assert r["model_steel"][0]["horizontal_ratio"] == .0074
    evidence = dict(model_sha256="abc", source="synthetic", piers={
        r["piers"][1]["id"]: dict(fck_mpa=40, extreme_compression_mpa=9,
            boundary_vertical_ratio=.007, vertical_ratio=.004, horizontal_ratio=.001,
            fy_mpa=500, factored_shear_kn=20000, horizontal_spacing_mm=200, rectangular=True)})
    result = wm.review_nbc_wall_model(data, "abc", wall_evidence=evidence)
    assert result["status"] == "DISCREPANCIES" and not result["code_acceptance"]
    p = result["piers"][1]
    assert p["boundary_required"] and p["shear"]["redesign_required"]
    assert "BOUNDARY_MAP_MISMATCH" in p["violations"]
    assert "BOUNDARY_STEEL_OUT_OF_RANGE" in p["violations"]
    assert "HORIZONTAL_REBAR_RATIO_LT_0_0025" in p["violations"]
    with pytest.raises(ValueError):
        wm.review_nbc_wall_model(data, "xyz", wall_evidence=evidence)


def test_unknown_shell_geometry_never_implies_acceptance():
    for data in ({}, {"shells":[]}, {"shells":[dict(category="SHEAR WALL")]}):
        r = wm.review_nbc_wall_model(data, "abc")
        assert r["status"] == "REVIEW_REQUIRED" and not r["code_acceptance"]
        assert r["missing_evidence"] and r["summary"]["pier_count"] == 0


def test_model_steel_override_opening_and_capacity_evidence():
    data = _mesh()
    r = wm.review_nbc_wall_model(data, "abc", material_basis="PEER_2015_12_SINGLE_SOURCE",
                                 material_overrides={"wall.rho_x": .001})
    assert "MODEL_HORIZONTAL_REBAR_RATIO_LT_0_0025" in r["issues"]
    opening = dict(interrupted_vertical_mm2=600, interrupted_horizontal_mm2=500,
                   additional_vertical_each_side_mm2=299, additional_horizontal_each_side_mm2=250,
                   vertical_bars_full_storey=True, horizontal_bars_development_length=True,
                   critical_opening_plane_shear_checked=True)
    evidence = dict(model_sha256="abc", source="synthetic",
                    openings={r["openings"][0]["id"]:opening},
                    piers={r["piers"][1]["id"]:dict(axial_flexure_verified=False,
                            horizontal_anchorage_verified=False, splicing_verified=False,
                            joint=dict(gross_area_mm2=1e6, shear_stress_mpa=.5, axial_force_kn=2000,
                                       fy_mpa=500, provided_vertical_mm2=0))})
    r = wm.review_nbc_wall_model(data, "abc", wall_evidence=evidence)
    assert {"VERTICAL_ADDITIONAL_BAR_AREA_EACH_SIDE_INSUFFICIENT", "INSUFFICIENT_JOINT_CROSSING_STEEL",
            "AXIAL_FLEXURE_UNVERIFIED", "HORIZONTAL_ANCHORAGE_UNVERIFIED",
            "SPLICING_UNVERIFIED"} <= set(r["issues"])


def test_shell_headers_have_independent_coupling_review():
    data = _mesh()
    r = wm.review_nbc_wall_model(data, "abc")
    header = r["coupling_beams"]["h"]
    assert header["ln_m"] == 2 and header["depth_m"] == 1 and header["tw_m"] == .6
    assert header["diagonals_required"] is None
    row = dict(fck_mpa=36, fy_mpa=500, alpha_deg=30, tau_ve_mpa=1.3, factored_vu_kN=870,
               diagonals=[dict(diameter_mm=16,bar_count=4),dict(confinement_spacing_mm=101)])
    evidence = dict(source="Fixture", model_sha256="abc", coupling_beams={"h": row})
    r = wm.review_nbc_wall_model(data, "abc", wall_evidence=evidence)
    c = r["coupling_beams"]["h"]
    assert c["diagonals_required"] and c["asd_mm2"] == pytest.approx(2000)
    assert "DIAGONAL_STEEL_AREA_SHORTFALL" in r["issues"]
    assert "CONFINEMENT_SPACING_EXCEEDED" in r["issues"]
    assert not c["code_accepted"]


def test_short_wall_return_and_header_are_distinct():
    data = _mesh()
    # Connect the outer edge of the short web return at both levels.
    def at(x, y, z):
        for key, point in data["nodes"].items():
            if list(point) == [x, y, z]:
                return int(key)
        tag = len(data["nodes"]) + 1
        data["nodes"][str(tag)] = [x, y, z]
        return tag
    data["shells"].append(dict(category="SHEAR WALL", object="cross",
        nodes=[at(0,6,0), at(0,12,0), at(0,12,3), at(0,6,3)],
        properties=dict(property="wall", thickness=.6)))
    review = wm.review_nbc_wall_model(data, "abc", material_basis="PEER_2015_12_SINGLE_SOURCE")
    assert review["summary"]["connected_section_count"] == 2
    assert review["summary"]["short_connected_returns"] == 1
    assert "WALL_LENGTH_TO_THICKNESS_LT_4" not in review["issues"]
    assert review["piers"][0]["length_thickness_ratio"] == pytest.approx(2/.6)
    assert review["coupling_beams"]["h"]["design_confinement_spacing_mm"] == 100
    assert review["model_steel"][0]["vertical_ratio"] == .0074
    assert review["model_steel"][0]["matches_layout_ratios"] is False
    assert review["model_steel"][0]["layout_vertical_ratio"] == pytest.approx(.005235987756)
    assert not review["code_acceptance"]
    # Coincident but disconnected end tags cannot merge sections.
    data["nodes"]["999"] = [0,6,3]
    data["shells"][-1]["nodes"][-1] = 999
    r = wm.review_nbc_wall_model(data,"abc")
    assert r["summary"]["short_connected_returns"] == 0
    # The pier still belongs to the 8 m wall with its door, so only the review note stays.
    assert "WALL_LENGTH_TO_THICKNESS_LT_4" not in r["issues"] and "SHORT_PIER_OF_WALL_WITH_OPENINGS" in r["advisories"]


def test_connected_c_section_keeps_directions_and_unmatched_corner_nodes():
    nodes, shells = {}, []

    def panel(name, a, b, bottom, top):
        tags = [nodes.setdefault((*xy, z), len(nodes) + 1)
                for xy, z in ((a, bottom), (b, bottom), (b, top), (a, top))]
        shells.append(dict(category="SHEAR WALL", object=name, nodes=tags,
                           properties=dict(property="wall", thickness=.6, E=33_541_020.)))

    for y in (0, 6):
        panel(f"arm-{y}", (0, y), (2, y), 0, 1)
        panel(f"arm-{y}", (0, y), (2, y), 1, 3)
    panel("spine", (0, 0), (0, 6), 0, 3)
    data = dict(nodes={str(tag): point for point, tag in nodes.items()}, shells=shells)
    strips = []
    for y in (0, 6):
        strips.append(dict(id=f"arm-{y}", start_xy_m=[0, y], end_xy_m=[2, y],
                           z_min_m=0, z_max_m=3, source_shell_indices=[0, 1] if y == 0 else [2, 3]))
    strips.append(dict(id="spine", start_xy_m=[0, 0], end_xy_m=[0, 6], z_min_m=0, z_max_m=3,
                       source_shell_indices=[4]))
    sections, _ = wm._connected_sections(data, strips)
    section, = sections
    x, y = section["directional_projections"].values()
    assert (x["centerline_length_mm"], y["centerline_length_mm"]) == (2000, 6000)
    assert (x["conditional_centerline_boundary_length_mm"], y["conditional_centerline_boundary_length_mm"]) == (400, 1200)
    assert x["nominal_face_length_mm"] == pytest.approx(2300)
    assert y["nominal_face_length_mm"] == pytest.approx(6600)
    assert x["nominal_face_length_over_thickness"] < 4 < y["nominal_face_length_over_thickness"]
    assert x["verified_effective_length_mm"] is None
    for corner in section["corner_lines"]:
        assert len(corner["shared_node_tags"]) == 2
        assert len(corner["unmatched_node_tags"]) == 1
        assert corner["intermediate_edge_transfer"] == "REVIEW_NATIVE_CONSTRAINTS"

    class Native:
        def getConstrainedNodes(self):
            return [nodes[0, 0, 1]]

        def getRetainedNodes(self):
            return [nodes[0, 0, 0]]

        def getEleTags(self):
            return list(range(len(shells)))

        def eleNodes(self, tag):
            return shells[tag]["nodes"]

    report = dict(connected_sections=sections, summary={})
    labels = {i: dict(category=shell["category"], source_object=shell["object"])
              for i, shell in enumerate(shells)}
    wm.attach_native_corner_evidence(Native(), report, labels)
    rows = {row["node_tag"]: row for corner in section["corner_lines"]
            for row in corner["native_intermediate_node_evidence"]}
    assert rows[nodes[0, 0, 1]]["status"] == "REVIEW_NATIVE_TRANSFER_PATH"
    assert rows[nodes[0, 6, 1]]["status"] == "NO_ADDITIONAL_NATIVE_ATTACHMENT_OBSERVED"
    assert report["summary"]["corner_nodes_without_additional_native_attachment"] == 1
    corner = next(row for row in section["corner_lines"] if row["plan_xy_m"] == [0, 6])
    geometry = wm._corner_transfer_geometry(
        data, {strip["id"]: strip for strip in strips}, corner, nodes[0, 6, 1], "arm-6")
    assert geometry["retained_nodes"][:2] == (nodes[0, 6, 0], nodes[0, 6, 3])
    assert geometry["host_object"] == "spine"
    assert geometry["reference_volume_m3"] == pytest.approx(6.)
    assert geometry["weights"] == pytest.approx((2/3, 1/3, 0., 0.))


@pytest.mark.parametrize("swap_axes", [False, True])
@pytest.mark.parametrize("factor", [1., 2.])
def test_native_four_retained_nodes_transfer_vertical_edge(swap_axes, factor):
    """A vertical edge must transfer force to both end nodes in any model direction."""
    ops = pytest.importorskip("openseespy.opensees")
    e = 33_541_020.
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        positions = ((0., 0., 0.), (0., 0., 4.), (3., 0., 0.), (0., 2., 0.), (0., 0., 1.))
        for tag, (x, y, z) in enumerate(positions, 1):
            ops.node(tag, *((y+12., x+7., z+10.) if swap_axes else (x, y, z)))
            ops.fix(tag, 0, 0, 0, 1, 1, 1)
        off_a, off_b = (4, 3) if swap_axes else (3, 4)
        ops.element("ASDEmbeddedNodeElement", 1, 5, 1, 2, off_a, str(off_b), "-K", factor*e)
        assert tuple(ops.eleNodes(1)) == (5, 1, 2, off_a, off_b)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        imposed = ((0., .001, .002), (.002, -.003, 0.), (.111, .22, -.333), (-.20, .25, .11))
        for node, vector in enumerate(imposed, 1):
            for dof, value in enumerate(vector, 1):
                ops.sp(node, dof, value)
        force = (5., -10., 17.)
        ops.load(5, *force, 0., 0., 0.)
        ops.constraints("Transformation")
        ops.numberer("Plain")
        ops.system("FullGeneral")
        ops.test("NormDispIncr", 1e-12, 10)
        ops.algorithm("Newton")
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static")
        assert ops.analyze(1) == 0
        ops.reactions()
        for node, weight in enumerate((.75, .25, 0., 0.), 1):
            assert ops.nodeReaction(node)[:3] == pytest.approx([-weight*f for f in force], abs=1e-7)
        stiffness = 4.**(1/3)*e*factor
        expected = [.75*a + .25*b + f/stiffness
                    for a, b, f in zip(*imposed[:2], force, strict=True)]
        assert ops.nodeDisp(5)[:3] == pytest.approx(expected, abs=1e-12)
    finally:
        ops.wipe()


def test_boundary_steel_advisory_vs_mandatory():
    for rho, compliant, advisory in [(.008,True,False),(.04,True,False),(.0587,True,True),
                                      (.06,True,True),(.0601,False,True),(.0079,False,False)]:
        check = rc.boundary_steel_screen(rho)
        assert check["ratio_pass"] is compliant
        assert check["practical_ratio_exceeded"] is advisory


def test_two_groups_use_smaller_area_and_header_own_thickness():
    data = _mesh()
    data["shells"][3]["properties"]["thickness"] = .8
    row = dict(fck_mpa=36, fy_mpa=500, alpha_deg=30, earthquake_shear_kN=880, factored_vu_kN=870,
               diagonals=[dict(bar_count=n,diameter_mm=25,confinement_spacing_mm=100) for n in (6,4)])
    evidence = dict(source="Fixture", model_sha256="abc", coupling_beams={"h": row})
    c=wm.review_nbc_wall_model(data,"abc",wall_evidence=evidence)["coupling_beams"]["h"]
    assert c["tau_ve_mpa"] == pytest.approx(1.1)
    assert c["diagonals_required"] is False
    assert c["supplied_bar_shear_resistance_kN"] == pytest.approx(1.74*math.pi*625*500*.5/1000)
    assert c["shear_demand_capacity_ratio"] > 1
    assert "CONFINEMENT_SPACING_EXCEEDED" not in c["violations"]
    row["tau_ve_mpa"] = 2
    with pytest.raises(ValueError, match="either"):
        wm.review_nbc_wall_model(data,"abc",wall_evidence=evidence)


def test_piers_beside_a_door_are_one_wall_for_the_length_rule():
    """The 2 m and 4 m piers with the 2 m door between them are one 8 m wall (Annex A 5.1(3), p. 76; 5.6(1), p. 79)."""
    data = _mesh()
    review = wm.review_nbc_wall_model(data, "abc")
    assert [(p["wall_length_mm"], p["whole_wall_length_mm"]) for p in review["piers"]] == [(2000, 8000), (4000, 8000)]
    assert "WALL_LENGTH_TO_THICKNESS_LT_4" not in review["issues"]
    assert "SHORT_PIER_OF_WALL_WITH_OPENINGS" in review["advisories"] and review["summary"]["short_pier_count"] == 1
    # Without the part above the door the piers are separate walls, and the short one is refused.
    data["shells"] = [s for s in data["shells"] if s["object"] != "h"]
    review = wm.review_nbc_wall_model(data, "abc")
    assert {p["whole_wall_length_mm"] for p in review["piers"] if p["wall_length_mm"] == 2000} == {2000}
    assert "WALL_LENGTH_TO_THICKNESS_LT_4" in review["issues"]
