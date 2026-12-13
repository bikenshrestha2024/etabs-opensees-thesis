"""Coupling-beam probe: element shear check and lintel-treatment ordering.

[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]
"""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    import openseespy.opensees  # noqa: F401
    HAVE = True
except Exception:
    HAVE = False
from components.nonlinear_time_history import coupling_beam_probe as P


@unittest.skipUnless(HAVE, "openseespy not installed")
class T(unittest.TestCase):
    def test_disp_beam_column_ignores_shear_and_timoshenko_does_not(self):
        r = P.dispbeam_ignores_shear()
        self.assertAlmostEqual(r["dispBeamColumn_GAs_x1"], r["dispBeamColumn_GAs_x0.01"], places=12)
        self.assertAlmostEqual(r["dispBeamColumn_GAs_x1"], r["euler_bernoulli_m"], delta=0.02 * r["euler_bernoulli_m"])
        self.assertAlmostEqual(r["ElasticTimoshenko_Av_x1"], r["timoshenko_m"], delta=0.01 * r["timoshenko_m"])
        self.assertGreater(r["ElasticTimoshenko_Av_x0.1"], 2 * r["ElasticTimoshenko_Av_x1"])

    def test_lintel_adds_stiffness_and_coupling_and_softer_beam_is_softer(self):
        none = P.run_case("NONE")
        a = P.run_case("A", lintel_factor=1.0)
        b_stiff = P.run_case("B", bending_factor=1.0, shear_factor=1.0)
        b_soft = P.run_case("B", bending_factor=0.15, shear_factor=0.1)
        self.assertGreater(a["stiffness_kN_per_m"], 1.5 * none["stiffness_kN_per_m"])
        self.assertGreater(b_stiff["stiffness_kN_per_m"], b_soft["stiffness_kN_per_m"])
        self.assertLess(abs(none["pier_a_axial_kN"]), 1.0)
        self.assertGreater(abs(a["pier_a_axial_kN"]), 50.0)
        self.assertAlmostEqual(a["pier_a_axial_kN"] + a["pier_b_axial_kN"], 0.0, delta=1e-3)


class Case3TransferTest(unittest.TestCase):
    def test_newmark_check_uses_variable_steps_and_raw_ground_acceleration(self):
        rows = []
        for t in [0., .005, .00625, .006875]:
            rows.append(dict(time_s=t, Storey_1_UX_m=t*t, Storey_1_UX_velocity_m_s=2*t,
                             Storey_1_UX_relative_accel_m_s2=2., ground_AccelX_m_s2=t,
                             Storey_1_UX_absolute_accel_m_s2=2.+t))
        result = P._check_newmark(rows, ["Storey_1_UX"])
        self.assertLess(result["max_acceleration_mismatch_m_s2"], 1e-10)
        self.assertFalse(result["accuracy_verified"])
        rows[2]["step_failed_attempts_total"] = 1
        audit = P._check_newmark(rows, ["Storey_1_UX"])
        self.assertEqual(audit["first_accepted_after_retry_s"], .00625)
        self.assertIn("REPLAY", audit["review"])
        self.assertFalse(audit["accuracy_verified"])
        rows[-1]["Storey_1_UX_absolute_accel_m_s2"] += 1
        with self.assertRaisesRegex(ValueError, "absolute"):
            P._check_newmark(rows, ["Storey_1_UX"])
        rows[-1]["Storey_1_UX_relative_accel_m_s2"] += 1
        with self.assertRaisesRegex(ValueError, "Newmark"):
            P._check_newmark(rows, ["Storey_1_UX"])

    def test_w42_deformation_uses_runtime_connectivity(self):
        from components.nonlinear_time_history.building_exploratory import _deformed_geometry
        from unittest.mock import Mock
        ops = Mock()
        ops.nodeCoord.return_value = [1., 2., 3.]
        data = dict(nodes={"1": [0.,0.,0.]},frames=[],shells=[
            dict(category="SHEAR WALL",object="831",nodes=[1,2,3,4]),
            dict(category="FLOOR",object="831",nodes=[1,5,6,7])])
        nodes, edges = _deformed_geometry(ops, data, {9000001:dict(nodes=[1,8])})
        self.assertEqual(edges, [[1,5,6,7],[1,8]])
        self.assertEqual(nodes["8"], [1.,2.,3.])
        self.assertNotIn("8",data["nodes"])

    def test_midspan_shear_recombines_to_published_displacement(self):
        one_hinge = P.lee_pinching4_arguments()
        half_hinge = P.lee_pinching4_arguments(half_span_slip=True)
        self.assertEqual(len(one_hinge), 28)
        self.assertAlmostEqual(one_hinge[0], 539.0)
        self.assertAlmostEqual(one_hinge[1], 0.0023)
        self.assertEqual(one_hinge[0:8:2], half_hinge[0:8:2])
        for whole, half in zip(one_hinge[1:8:2], half_hinge[1:8:2]):
            self.assertAlmostEqual(whole, 2 * half)
        self.assertEqual(one_hinge[8:], half_hinge[8:])


    @unittest.skipUnless(HAVE, "openseespy not installed")
    def test_pinching4_native_response_yields_and_softens(self):
        import math
        import openseespy.opensees as ops

        ops.wipe()
        try:
            ops.uniaxialMaterial("Pinching4", 1, *P.lee_pinching4_arguments(half_span_slip=True))
            ops.testUniaxialMaterial(1)
            points = [(0.00115, 539.0), (0.01145, 615.0), (0.08, 646.0), (0.1143, 185.0)]
            for slip, expected in points:
                ops.setStrain(slip)
                self.assertAlmostEqual(ops.getStress(), expected, places=5)
            for slip in (0.04, 0.0, -0.01145, 0.0, 0.02):
                ops.setStrain(slip)
                self.assertTrue(math.isfinite(ops.getStress()))
        finally:
            ops.wipe()


    @unittest.skipUnless(HAVE, "openseespy not installed")
    def test_source_strip_transfers_midspan_slab_load_in_both_models(self):
        import openseespy.opensees as ops
        from components.nonlinear_time_history.material_source_sets import peer_single_source

        nodes, lookup = {}, {}
        wall = dict(property="Web", thickness=0.6, E=33e6, nu=0.2, weight=25.0)
        slab = dict(wall, thickness=0.15)
        shells = []

        def quad(source, category, coordinates, properties, area):
            tags = []
            for xyz in coordinates:
                tag = lookup.setdefault(xyz, len(lookup) + 1)
                nodes[str(tag)] = xyz
                tags.append(tag)
            shells.append(dict(object=source, category=category, nodes=tags,
                               properties=properties, area=area))

        for source, xa, xb, elevations in (("541", 13, 14, (60.8, 63.1, 64.6)),
                                           ("831", 14, 15, (63.1, 64.6)),
                                           ("831", 15, 16, (63.1, 64.6)),
                                           ("565", 16, 17, (60.8, 63.1, 64.6))):
            for za, zb in zip(elevations, elevations[1:]):
                quad(source, "SHEAR WALL", ((xa, 12, za), (xb, 12, za),
                                          (xb, 12, zb), (xa, 12, zb)), wall, zb - za)
        for source, ya, yb in (("876", 11, 12), ("153", 12, 13)):
            for xa, xb in ((14, 15), (15, 16)):
                quad(source, "FLOOR", ((xa, ya, 64.6), (xb, ya, 64.6),
                                      (xb, yb, 64.6), (xa, yb, 64.6)), slab, 1.0)
        audit = dict(units_requested="kN-m-C", applied_area_loads=[
            dict(object=o, pattern="Live", direction_code=10, coordinate_system="Global", value=4.0)
            for o in ("876", "153")], etabs_load_pattern_self_weight_multipliers=[
                dict(pattern="Self Weight", multiplier=1.0)])
        ledger = [dict(source="AREA:" + o, pattern="Live", component="area_load", downward_kN=8.0)
                  for o in ("876", "153")]
        data = dict(nodes=nodes, shells=shells, load_provenance=ledger)
        strip = P._case3_strip(data)
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for tag, xyz in nodes.items():
            ops.node(int(tag), *xyz)
        ops.node(1000, 15., 11., 64.6)
        ops.rigidDiaphragm(3, 1000, *strip[5])
        data["diaphragms"] = [dict(master_tag=1000, storey_number=17, slave_node_tags=strip[5])]
        labels = P._building_w42(ops, data)
        self.assertEqual(len(labels), 10)
        self.assertEqual(len(ops.getEleTags()), 10)
        self.assertEqual(len(ops.getConstrainedNodes()), 5)
        self.assertEqual(set(strip[5] + strip[6]) & set(ops.getConstrainedNodes()), set(strip[5]))
        self.assertTrue(set(strip[6]) <= {n for tag in labels for n in ops.eleNodes(tag)})
        self.assertEqual(sum(ops.eleType(tag) == "ZeroLength" for tag in labels), 2)
        ops.wipe()
        loads, totals = P._slab_strip_loads(strip[2], audit, data)
        self.assertEqual(totals, {"Live": 16.0, "Self Weight": 15.0})
        self.assertEqual(len(strip[5]), 3)
        assignment = peer_single_source()
        web = assignment["fsam_panels"]["web"]
        assignment.update(wall_boundary_mapping=None, wall_regions=[
            {"property": "Web", "reinforcement": dict(fsam_rouX_horizontal=web["rho_x"],
                                                     fsam_rouY_vertical=web["rho_y"])}])
        try:
            for separate in (False, True):
                result = P._solve_slab_strip(ops, strip, {"slab_bending_factor": 0.25},
                                             assignment, loads, separate=separate, tolerance=1e-6)
                self.assertAlmostEqual(result["applied_down_kN"], 31.0)
                self.assertAlmostEqual(result["global_Fz_error_kN"], 0.0, delta=1e-3)
                self.assertAlmostEqual(result["interface_Fz_error_kN"], 0.0, delta=1e-3)
                self.assertGreater(result["slab_to_lintel_edge_kN"][strip[5][1]], 0.0)
                self.assertEqual(len(result["hinge_end_1_Fz_kN"]), 2 if separate else 0)
            ledger[0]["downward_kN"] = 16.0
            with self.assertRaisesRegex(ValueError, "Source pressure differs"):
                P._slab_strip_loads(strip[2], audit, data)
        finally:
            ops.wipe()


if __name__ == "__main__":
    unittest.main()
