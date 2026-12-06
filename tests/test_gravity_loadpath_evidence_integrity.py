"""Solver-free regression gates for saved gravity force evidence integrity."""
import copy
import math
import unittest

from components.gravity.load_path_formulas import (
    recovered_vertical_transfers, vertical_joint_balance, recovered_interface_resultants,
)


def valid_payload():
    return {
        "nodes": [{"tag": 1, "z_m": 0.0}, {"tag": 2, "z_m": 3.0}],
        "elements": [{"tag": 101, "nodes": [1, 2]}],
        "global_end_forces": [{
            "tag": 101, "nodes": [1, 2],
            "forces": [0, 0, 10, 0, 0, 0, 0, 0, -10, 0, 0, 0],
        }],
        "reactions": [{"node_tag": 1, "rz_kN": 10.0}],
    }


class GravityLoadPathIntegrityTests(unittest.TestCase):
    def test_valid_floor_cut_and_signed_joint_balance_are_unchanged(self):
        payload = valid_payload()
        cuts = recovered_vertical_transfers(payload, [0, 3])
        self.assertEqual(cuts[0]["lower_face_resisting_Fz_kN"], 10)
        self.assertEqual(cuts[1]["crossing_elements"], 0)
        rows = vertical_joint_balance(payload, {2: -10})
        self.assertTrue(all(r["residual_Fz_kN"] == 0 for r in rows))

    def test_prepared_cut_geometry_matches_legacy_signed_sums(self):
        import random

        rng = random.Random(7821)
        for case in range(200):
            nodes = [{"tag": j+1, "z_m": rng.choice(
                [0., 3.8, 3.8000001, 3.8000002, 7.6])} for j in range(8)]
            elements, forces = [], []
            for i in range(12):
                tags = rng.sample(range(1, 9), rng.choice([2, 4]))
                elements.append({"tag": i, "nodes": tags})
                forces.append({"tag": i, "nodes": tags,
                    "forces": [rng.uniform(-1e16, 1e16) for _ in range(6*len(tags))]})
            payload = {"nodes": nodes, "elements": elements,
                       "global_end_forces": forces}
            levels = [rng.choice([0., 3.8, 3.8000001, 7.6])
                      for _ in range(rng.randrange(6))]
            xyz = {n["tag"]: n for n in nodes}
            expected = []
            # Original cut arithmetic and ordering, independent of preparation.
            for level in sorted(set(map(float, levels))):
                total, count = 0., 0
                for element, vector in zip(elements, forces):
                    z = [float(xyz[n]["z_m"]) for n in element["nodes"]]
                    if min(z) > level+1e-7 or max(z) <= level+1e-7:
                        continue
                    total += sum(float(vector["forces"][6*i+2])
                                 for i, zz in enumerate(z) if zz <= level+1e-7)
                    count += 1
                expected.append(dict(elevation_m=level, crossing_elements=count,
                    lower_face_resisting_Fz_kN=total,
                    basis="RECOVERED_GLOBAL_ELEMENT_END_FORCES_AT_MESH_INTERFACE"))
            with self.subTest(case=case):
                self.assertEqual(recovered_vertical_transfers(payload, levels), expected)

        p = valid_payload()
        old = recovered_vertical_transfers(p, [0., 3.])
        p["nodes"][1]["z_m"] = 6.
        self.assertEqual(recovered_vertical_transfers(p, [0., 3.])[1]["crossing_elements"], 1)
        self.assertEqual(old[1]["crossing_elements"], 0)

    def test_six_dof_cut_and_source_components(self):
        p=valid_payload()
        p.update(ok=True,support_node_tags=[1])
        for n in p["nodes"]:
            n.update(x_m=2.,y_m=3.)
        p["reactions"][0].update(rx_kN=0.,ry_kN=0.,mx_kNm=0.,my_kNm=0.,mz_kNm=0.)
        labels=[dict(tag=101,nodes=[1,2],category="COLUMN",object="C1")]
        result=recovered_interface_resultants(p,[0,1,3],{2:[0,0,-10,0,0,0]},
                                              source_elements=labels)
        cut=result["interfaces"][0]
        self.assertEqual(cut["cut_resultant"],[0,0,10,30,-20,0])
        self.assertEqual(cut["lower_free_body_residual"],[0]*6)
        self.assertEqual(cut["upper_free_body_residual"],[0]*6)
        self.assertEqual(result["interfaces"][1]["off_interface_elements"],1)
        self.assertEqual(result["source_object_contributions"][0]["source_object"],"C1")
        self.assertEqual(result["interfaces"][-1]["cut_resultant"],[0]*6)
        with self.assertRaisesRegex(ValueError,"crosswalk"):
            recovered_interface_resultants(p,[0],{},source_elements=[])
        p["reactions"][0]["mx_kNm"]=float("nan")
        with self.assertRaisesRegex(ValueError,"Nonfinite support"):
            recovered_interface_resultants(p,[0],{})

    def test_multi_cut_matches_unfiltered_single_cut_results(self):
        import random

        rng = random.Random(7821)
        for case in range(80):
            nodes = [
                dict(tag=n, x_m=rng.uniform(-5., 5.), y_m=rng.uniform(-5., 5.),
                     z_m=rng.choice([0., 3.8, 3.8000001, 3.8000002, 7.6]))
                for n in range(1, 9)
            ]
            elements, forces, labels = [], [], []
            for tag in range(12):
                ns = rng.sample(range(1, 9), rng.choice([2, 4]))
                elements.append(dict(tag=tag, nodes=ns))
                forces.append(dict(tag=tag, nodes=ns,
                    forces=[rng.uniform(-1e16, 1e16) for _ in range(6*len(ns))]))
                labels.append(dict(tag=tag, nodes=ns,
                    category='WALL' if tag % 2 else 'FRAME', object=str(tag % 3)))
            reaction_keys = ('rx_kN', 'ry_kN', 'rz_kN', 'mx_kNm', 'my_kNm', 'mz_kNm')
            p = dict(ok=True, nodes=nodes, elements=elements,
                     global_end_forces=forces, support_node_tags=[1, 2],
                     reactions=[dict(node_tag=n, **{
                         k: rng.uniform(-1e5, 1e5) for k in reaction_keys
                     }) for n in (1, 2)])
            applied = {n: [rng.uniform(-1e5, 1e5) for _ in range(6)]
                       for n in (1, 3, 5, 8)}
            levels = [7.6, 0., 3.8, 3.8000001, 3.8]
            kwargs = {'source_elements': labels if case % 2 else None}
            actual = recovered_interface_resultants(p, levels, applied, **kwargs)
            # Single-cut calls use the original unfiltered traversal.
            reference = [recovered_interface_resultants(p, [z], applied, **kwargs)
                         for z in sorted(set(levels))]
            expected = dict(reference[0])
            for field in ('interfaces', 'source_object_contributions'):
                expected[field] = [row for result in reference for row in result[field]]
            with self.subTest(case=case):
                self.assertEqual(actual, expected)

    def test_duplicate_nodes_cannot_silently_replace_geometry(self):
        p = valid_payload()
        p["nodes"].append({"tag": "1", "z_m": 100.0})
        with self.assertRaisesRegex(ValueError, "Duplicate node tag"):
            recovered_vertical_transfers(p, [0])

    def test_duplicate_element_and_force_tags_cannot_be_overwritten(self):
        p = valid_payload()
        p["elements"].append(copy.deepcopy(p["elements"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate element tag"):
            recovered_vertical_transfers(p, [0])
        p = valid_payload()
        p["global_end_forces"].append(copy.deepcopy(p["global_end_forces"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate global force tag"):
            recovered_vertical_transfers(p, [0])

    def test_off_cut_nonfinite_vector_rejected_even_without_levels(self):
        p = valid_payload()
        p["global_end_forces"][0]["forces"][2] = math.nan
        with self.assertRaisesRegex(ValueError, "Nonfinite global end-force"):
            recovered_vertical_transfers(p, [])
        with self.assertRaisesRegex(ValueError, "Nonfinite global end-force"):
            vertical_joint_balance(p, {2: -10})

    def test_bad_endpoint_and_nonfinite_floor_elevation_rejected(self):
        p = valid_payload()
        p["elements"][0]["nodes"] = [1, 99]
        p["global_end_forces"][0]["nodes"] = [1, 99]
        with self.assertRaisesRegex(ValueError, "absent node"):
            recovered_vertical_transfers(p, [0])
        p = valid_payload()
        with self.assertRaisesRegex(ValueError, "Nonfinite requested floor"):
            recovered_vertical_transfers(p, [float("nan")])
        p = valid_payload()
        p["nodes"][0]["z_m"] = float("inf")
        with self.assertRaisesRegex(ValueError, "Nonfinite node elevation"):
            recovered_vertical_transfers(p, [0])

    def test_duplicate_or_nonfinite_reactions_are_not_silently_accepted(self):
        p = valid_payload()
        p["reactions"].append({"node_tag": "1", "rz_kN": 0})
        with self.assertRaisesRegex(ValueError, "Duplicate support reaction"):
            vertical_joint_balance(p, {2: -10})
        p = valid_payload()
        p["reactions"][0]["rz_kN"] = math.inf
        with self.assertRaisesRegex(ValueError, "Invalid support reaction"):
            vertical_joint_balance(p, {2: -10})

    def test_nonfinite_unknown_or_colliding_applied_load_is_rejected(self):
        p = valid_payload()
        with self.assertRaisesRegex(ValueError, "Invalid applied-load"):
            vertical_joint_balance(p, {2: math.nan})
        with self.assertRaisesRegex(ValueError, "Invalid applied-load"):
            vertical_joint_balance(p, {999: -10})
        with self.assertRaisesRegex(ValueError, "Duplicate applied-load"):
            vertical_joint_balance(p, {2: -5, "2": -5})



    def test_reuses_validated_nonvertical_components(self):
        class CountedForce(float):
            calls = 0

            def __float__(self):
                type(self).calls += 1
                return super().__float__()

        p = valid_payload()
        p["nodes"][1]["z_m"] = 9.
        p["global_end_forces"][0]["forces"][0] = CountedForce(0)
        rows = recovered_vertical_transfers(p, [0, 3, 6, 9])
        self.assertEqual([r["lower_face_resisting_Fz_kN"] for r in rows],
                         [10., 10., 10., 0.])
        self.assertEqual(CountedForce.calls, 1)
        p["global_end_forces"][0]["forces"][0] = math.nan
        for levels in ([], [9.]):
            with self.assertRaisesRegex(ValueError, "Nonfinite global end-force"):
                recovered_vertical_transfers(p, levels)


if __name__ == "__main__":
    unittest.main()
