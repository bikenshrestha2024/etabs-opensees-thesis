"""Largest use of each member over the earthquake records. [REF docs/source/tests/test_record_demands.py.md]"""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from components.nonlinear_time_history import record_demands as r

HOOPS = dict(stress_MPa=2.0, concrete_MPa=.5, stress_limit_MPa=4.0, provided_mm2_per_m=2000.)


def design():
    # d = 1,000 mm for the beam and 1,000 mm for the column with the numbers below
    beam = dict(segments=[7], width_mm=500., V_analysis_kN=800., V_capacity_kN=1000., T_kNm=0., hoops=HOOPS)
    column = dict(segment=2, size_mm=1100., V_analysis_kN=2200., V_capacity_kN=100., hoops=HOOPS)
    return dict(beams=[beam], columns=[column])


def row(check, use, storey=3, member="a"):
    return dict(check=check, storey=storey, member=member, use=use, demand=use, limit=1.)


class ShearStrengthTests(unittest.TestCase):
    def test_the_solver_counts_frames_from_one_and_the_design_from_zero(self):
        self.assertEqual(set(r.shear_strengths(design())), {100008, 100003})

    def test_strength_is_concrete_and_hoops_up_to_the_stress_limit(self):
        found = r.shear_strengths(design())
        steel = 2.0 * .87 * 415                                  # N per mm of length
        self.assertAlmostEqual(found[100008], (.5 * 500 + steel) * 1000 / 1e3)
        self.assertAlmostEqual(found[100003], (.5 * 1100 + steel) * 1000 / 1e3)
        strong = dict(HOOPS, provided_mm2_per_m=1e5)
        self.assertAlmostEqual(r.shear_strengths(dict(beams=[dict(design()["beams"][0], hoops=strong)], columns=[]))[100008], 4.0 * 500 * 1000 / 1e3)

    def test_torsion_is_taken_out_before_the_depth_is_read_back(self):
        beam = dict(design()["beams"][0], V_capacity_kN=840., T_kNm=50.)      # 840 + 1.6*50/0.5 = 1,000 kN
        self.assertAlmostEqual(r.shear_strengths(dict(beams=[beam], columns=[]))[100008], r.shear_strengths(design())[100008])

    def test_hoops_sized_for_a_brace_pull_do_not_shrink_the_beam(self):
        # The stress of the hoops belongs to the largest of three shears. Here the pull of the brace gives the 1,000 kN.
        beam = dict(design()["beams"][0], V_analysis_kN=300., V_capacity_kN=600., V_brace_pull_kN=1000.)
        self.assertAlmostEqual(r.shear_strengths(dict(beams=[beam], columns=[]))[100008], r.shear_strengths(design())[100008])

    def test_two_face_depth_controls_even_when_static_stress_includes_extra_pull(self):
        made = design()
        beam = made["beams"][0]
        beam.update(depth_mm=1050., T_kNm=50., hoops=dict(HOOPS))
        for top, bottom in ((924., 989.), (989., 924.)):
            beam.update(top_effective_mm=top, bottom_effective_mm=bottom)
            for pull in (1000., 1200.):
                beam["hoops"]["stress_MPa"] = (1.05 * pull + 1.6 * 50 / .5) * 1000 / (500 * 924)
                self.assertAlmostEqual(r.shear_strengths(made)[100008], (.5 * 500 + 2 * .87 * 415) * 924 / 1000)

    def test_invalid_scheduled_depth_cannot_fall_back_to_enveloped_stress(self):
        for bad in (None, 0., -5., float("nan"), float("inf"), 1051.):
            made = design()
            beam = made["beams"][0]
            beam.update(depth_mm=1050., top_effective_mm=924.)
            if bad is not None:
                beam["bottom_effective_mm"] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "effective depth"):
                r.shear_strengths(made)


class BeamTorsionTests(unittest.TestCase):
    """The torsion of a beam acts together with its shear, but a cracked beam in a frame carries no more than its cracking torque."""

    def run_of(self, shear, torque):
        import numpy as np
        channels = ["N", "VY", "VZ", "T", "MY", "MZ"]
        values = np.zeros((len(shear), 1, 6))
        values[:, 0, 1], values[:, 0, 3] = shear, torque
        members = mock.Mock(time=np.arange(len(shear)) * .1, index=dict(groups=[dict(category="BEAM", tags=[100008])]))
        members.group.return_value = (["7"], channels, values)
        return dict(members=members, states=[dict(category="BEAM", member="7", element="100008", storey="13")])

    def test_the_cracking_torque_of_a_solid_section(self):
        # ACI 318-25 Table 22.7.5.1(a) in psi: 4 sqrt(f'c) Acp^2 / pcp, with f'c = 0.8 x 45 MPa
        psi = 4.4482216152605 / 25.4 ** 2
        self.assertAlmostEqual(r.cracking_torque(480., 1000., 45.), 4 * (36 / psi) ** .5 * psi * 480000. ** 2 / 2960. / 1e6, places=6)
        self.assertAlmostEqual(r.cracking_torque(480., 1000., 45.), 155.1, places=1)

    def test_shear_and_torsion_count_at_the_same_time(self):
        made = design()
        made["beams"][0].update(depth_mm=1000., fck_MPa=45.)
        limit = r.shear_strengths(made)[100008]
        found = r.beam_shear_torsion(self.run_of([-900., 100., 0.], [10., -60., 0.]), made)
        self.assertEqual([(k, s, m) for k, s, m, *_ in found], [("beam_shear_torsion", "13", "7")])
        self.assertAlmostEqual(found[0][3], 900 + 1.6 * 10 / .5)          # not 900 with 60, which never meet
        self.assertAlmostEqual(found[0][4], limit)

    def test_the_torque_stops_at_cracking(self):
        made = design()
        made["beams"][0].update(depth_mm=1000., fck_MPa=45.)
        found = r.beam_shear_torsion(self.run_of([100.], [900.]), made)
        self.assertAlmostEqual(found[0][3], 100 + 1.6 * r.cracking_torque(500., 1000., 45.) / .5)

    def test_a_run_without_member_histories_gives_no_rows(self):
        self.assertEqual(r.beam_shear_torsion(dict(members=None, states=[]), design()), [])


class WallBarTests(unittest.TestCase):
    def test_every_panel_of_a_wall_counts_and_the_limit_is_the_yield_strain(self):
        """The nonlinear check of NBC 105:2025 §9.3.3.2 needs a deformation, so the horizontal bars are read from the recorders."""
        files = {"Wall_Peak_First_Panel_SteelX_2.out": ([-.0004, 0.], [.0010, .0002]), "Wall_Peak_Last_Panel_SteelX_2.out": ([-.0001, -.0003], [.0020, .0001]),
                 "Wall_Peak_Last_Panel_SteelY_2.out": ([0., 0.], [.0100, .0100]), "Wall_Peak_First_Panel_Strut1_2.out": ([-.0021, -.0002], [.0090, .0001]),
                 "Wall_Peak_Last_Panel_Strut2_2.out": ([-.0007, -.0014], [.0001, .0080])}
        with tempfile.TemporaryDirectory() as folder:
            native = []
            for name, (low, high) in files.items():
                part = "concrete" if "Strut" in name else "steel"
                native.append(dict(file=name, tags=[501, 502], channels=[f"{part}_strain", f"{part}_stress_kN_m2"]))
                peaks = (low, high, [max(-a, b) for a, b in zip(low, high)])
                (Path(folder) / name).write_text("\n".join(" ".join(f"{v} 1.0" for v in one) for one in peaks))
            (Path(folder) / "Full_Recorder_Index.json").write_text(json.dumps(dict(native=native)))
            run = dict(data=Path(folder), index=dict(native=native), states=[
                dict(category="WALL", member="40", element="501", storey="13"), dict(category="WALL", member="41", element="502", storey="2"),
                dict(category="BEAM", member="7", element="100001", storey="1")])
            bars, struts = r.wall_shear_strains(run)
        self.assertEqual(bars, [("13", "40", .0020), ("2", "41", .0003)])
        self.assertEqual(struts, [("13", "40", .0021), ("2", "41", .0014)])      # opening of a crack is no compression
        self.assertAlmostEqual(r.yield_strain(dict(steel_fy_MPa=500.)), .0025)

    def test_a_run_without_these_recorders_gives_no_rows(self):
        self.assertEqual(r.wall_shear_strains(dict(data=Path("."), index=dict(native=[]), states=[])), ([], []))


class WallShearStrengthTests(unittest.TestCase):
    def test_expected_strength_grows_with_the_bars_up_to_the_concrete_limit(self):
        """PEER 2017/06 Eq. 4-2 in psi: 1.5 (2 sqrt(f'ce) + rho fye), at most 15 sqrt(f'ce), with f'ce = 1.3 x 0.8 fck."""
        psi = 4.4482216152605 / 25.4 ** 2                                         # MPa
        root = (1.3 * .8 * 45 / psi) ** .5 * psi                                  # sqrt(f'ce) of the psi formula, in MPa
        self.assertAlmostEqual(r.expected_wall_shear(45., 500., .004), 1.5 * (2 * root + 2.0), places=6)
        self.assertAlmostEqual(r.expected_wall_shear(45., 500., .02), 15 * root, places=6)
        self.assertAlmostEqual(15 * root, 8.52, places=2)

    def test_the_aci_rule_is_a_check_of_the_project_and_not_a_side_reference(self):
        for key in ("wall_shear_storey", "wall_shear_pier", "wall_aci_concrete", "wall_aci_bars"):
            self.assertIn("ACI 318-25", r.CHECKS[key].basis)
            self.assertNotIn("ide reference", r.CHECKS[key].basis)
        self.assertIn("screen", r.CHECKS["wall_shear"].title)

    def test_the_coupling_beam_row_says_that_the_rotation_starts_at_yield(self):
        check = r.CHECKS["coupling_turn"]
        self.assertEqual(check.title, "Hinge rotation after yield")
        self.assertIn("Naish et al. 2013 Table 5", check.basis)
        self.assertIn("without the bending of the beam", check.basis)

    def test_the_strains_that_the_aci_strength_asks_for(self):
        """The strength holds for mean strains below 0.005 in the concrete and 0.01 in the vertical bars. The wall table is in thousandths."""
        walls = [dict(storey=2, member="8924", tension=4., compression=1.5), dict(storey=1, member="8925", tension=None, compression=None)]
        self.assertEqual(r.aci_strains(walls), [("wall_aci_concrete", 2, "8924", .0015, .005), ("wall_aci_bars", 2, "8924", .004, .01)])

    def test_a_whole_wall_takes_the_least_bars_of_its_piers(self):
        walls = [dict(pier="X6_Z0-2.3_X6-8", horizontal_ratio=.010), dict(pier="X6_Z0-2.3_X10-14", horizontal_ratio=.008),
                 dict(pier="X6_Z3.8-6.1_X6-8", horizontal_ratio=.003), dict(pier="X12_Z0-2.3_X6-8", horizontal_ratio=.004)]
        planes = [dict(storey=1, plane="X6_Z0-2.3_X6-18", shear_kN=24000., area=4.8, limit=.62 * 45 ** .5)]
        (storey, plane, stress, strength), = r.wall_shear_strengths(planes, dict(walls=walls, steel_fy_MPa=500.))
        self.assertEqual((storey, plane), (1, "X6_Z0-2.3_X6-18"))
        self.assertAlmostEqual(stress, 5.0)
        self.assertAlmostEqual(strength, r.expected_wall_shear(45., 500., .008))

    def test_a_steel_plate_sets_the_strength_where_it_is_stronger(self):
        """The plate alone or the concrete wall alone counts, never both. The pier without a plate lowers the share of the whole wall."""
        walls = [dict(pier=f"X6_Z0-2.3_X{ends}", horizontal_ratio=.002, length_mm=size, thickness_mm=600., plate_mm=plate)
                 for ends, size, plate in (("6-8", 2000., 60.), ("10-14", 4000., 60.), ("16-18", 2000., 0.))]
        planes = [dict(storey=1, plane="X6_Z0-2.3_X6-18", shear_kN=24000., area=4.8, limit=.62 * 45 ** .5)]
        found, = r.wall_shear_strengths(planes, dict(walls=walls, steel_fy_MPa=500.))
        self.assertAlmostEqual(found[3], max(.6 * 345 * 60 / 600 * 6 / 8, r.expected_wall_shear(45., 500., .002)))
        self.assertAlmostEqual(found[3], 15.525)

    def test_the_aci_rows_of_the_run_are_used_as_saved(self):
        """The saved rows already know the steel plates. A second calculation here would judge a plated wall by its concrete."""
        saved = [dict(scope="STOREY", storey="2", member="All X walls", stress_MPa="4.5", limit_MPa="5.97"),
                 dict(scope="PIER", storey="2", member="X6_Z3.8-6.1_X6-8", stress_MPa="5.0", limit_MPa="5.97")]
        self.assertEqual(r.aci_shear(dict(aci_checks=saved)), [("wall_shear_storey", 2, "All X walls", 4.5, 5.97), ("wall_shear_pier", 2, "X6_Z3.8-6.1_X6-8", 5.0, 5.97)])
        self.assertEqual(r.aci_shear({}), [])

    def test_the_concrete_alone_is_a_side_value_of_a_plated_design(self):
        rows = [dict(scope="PIER", storey=2, member="P1", stress_MPa=5., limit_MPa=3.88, decides="concrete")]
        with mock.patch.object(r.aci_wall_shear, "rows_of_design", return_value=rows) as asked:
            design = dict(walls=[dict(pier="P1", plate_mm=28.)])
            self.assertEqual(r.concrete_shear({}, design), [("wall_shear_pier_concrete", 2, "P1", 5., 3.88)])
            self.assertEqual(asked.call_args.kwargs, dict(plates=False))
            self.assertEqual(r.concrete_shear({}, dict(walls=[dict(pier="P1", plate_mm=0.)])), [])         # without a plate the deciding row says it

    def test_a_changed_rule_asks_for_a_new_reading_of_the_run(self):
        """The values are kept beside the run. They belong to the limits that were in force then."""
        before = r.reading_tag(Path("20261226_093822/Reinforcement_Design.json"))
        with mock.patch.dict(r.CHECKS, brace_shortening=r.CHECKS["brace_shortening"]._replace(basis="Another rule")):
            self.assertNotEqual(r.reading_tag(Path("20261226_093822/Reinforcement_Design.json")), before)
        self.assertEqual(before, json.loads(json.dumps(before)))

    def test_the_part_that_carries_the_wall_is_named(self):
        """A lower use can come from the plate alone, so the row says so."""
        saved = dict(scope="PIER", storey="2", member="P1", stress_MPa="5.0", limit_MPa="6.687", decides="plate")
        self.assertEqual(r.aci_shear(dict(aci_checks=[saved]))[0][2], "P1, plate alone")
        self.assertEqual(r.aci_shear(dict(aci_checks=[dict(saved, decides="concrete")]))[0][2], "P1")


class WallShearAngleTests(unittest.TestCase):
    def test_horizontal_bars_never_extrapolate_past_the_stress_limit(self):
        """[REF NBC 105:2025 Annex A §5.2(4)]"""
        wall = lambda name, plate: dict(pier=name, length_mm=2000., thickness_mm=600., vertical_steel_mm2=30000., fck_MPa=45., horizontal_bars=[16., 100.], plate_mm=plate)
        checked = lambda name, shear: dict(pier=name, z_min_m="0", length_mm=2000., thickness_mm=600., shear_kN=shear, steel_provided_mm2=402.)
        aci = lambda name, use, decides="plate": dict(scope="PIER", storey=1, member=name, stress_MPa=use, limit_MPa=1., use=use, decides=decides)
        run = dict(members=None, index=dict(storey_base_z_m=[0.]), pier_checks=[checked("P", 3957.), checked("H", 6000.), checked("W", 9000.), checked("C", 3957.)],
                   aci_checks=[aci("P", .38), aci("H", .6), aci("W", 1.1), aci("C", .5, "concrete")])
        found = {(check, pier): (need, have) for check, _, pier, need, have in r.horizontal_bars(run, dict(steel_fy_MPa=500., walls=[wall(n, 36.) for n in "PHWC"]))}
        least = .0025 * 600 * 100
        self.assertEqual(found["wall_bars", "P"], (least, 402.))                  # the plate alone carries the shear
        self.assertEqual(found["wall_bars", "H"], (least, 402.))                  # also above 0.62√fck
        self.assertNotIn(("wall_bars", "W"), found)   # exceeded plate screen, no bar fallback
        self.assertNotIn(("wall_bars", "C"), found)   # no verified plate-alone result
        self.assertNotIn(("wall_bars_concrete", "H"), found)   # above RC ceiling
        self.assertNotIn(("wall_bars_concrete", "W"), found)
        self.assertIn(("wall_bars_concrete", "P"), found)
        self.assertTrue(r.CHECKS["wall_bars_concrete"].side and not r.CHECKS["wall_bars"].side)
        plain = r.horizontal_bars(dict(run, aci_checks=[]), dict(steel_fy_MPa=500., walls=[wall(n, None) for n in "PHWC"]))
        self.assertEqual({check for check, *_ in plain}, {"wall_bars"})           # without a plate there is nothing to compare
        self.assertEqual([need for *_, need, _ in plain], [found["wall_bars_concrete", n][0] for n in "PC"])

    def test_the_angle_of_a_pier_is_the_weighted_mean_of_its_elements(self):
        """Shear displacement over height. A longer element counts more."""
        with tempfile.TemporaryDirectory() as folder:
            name = "Wall_Peak_Shear_Deformation.out"
            native = [dict(file=name, tags=[501, 502, 503], channels=["shear_deformation"])]
            (Path(folder) / name).write_text("-0.004 0.0 -0.001\n0.001 0.002 0.0\n0.004 0.002 0.001")
            (Path(folder) / "Full_Recorder_Index.json").write_text(json.dumps(dict(native=native, wall_shell_tags={"40": 501, "41": 502, "42": 503})))
            run = dict(data=Path(folder), index=dict(native=native, wall_shell_tags={"40": 501, "41": 502, "42": 503}))
            shells = {40: ("P1", 2, 1.0, 1.0), 41: ("P1", 2, 1.0, 3.0), 42: ("P2", 3, .5, 1.0)}        # pier, storey, height, length
            self.assertEqual([(s, p, round(a, 9)) for s, p, a in r.wall_shear_angles(run, shells)], [(2, "P1", (.004 * 1 + .002 * 3) / 4), (3, "P2", .002)])

    def test_a_run_without_the_recorder_gives_no_rows(self):
        self.assertEqual(r.wall_shear_angles(dict(data=Path("."), index=dict(native=[])), {}), [])


class BraceDeformationTests(unittest.TestCase):
    def test_only_the_part_beyond_buckling_and_yield_counts(self):
        """The force stops rising when a brace buckles, so its shortening shows how far it went."""
        area = .4 ** 2 - .368 ** 2
        card = dict(source="1238", width_m=.4, wall_m=.016, length_m=4.84, yield_kN=345000 * area, buckling_kN=.93 * 345000 * area)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Buckling_Braces.json").write_text(json.dumps(dict(braces=[card])))
            run = dict(data=Path(folder))
            limits = r.brace_limits(run)["1238"]
            rows = [dict(storey="13", brace="1238", shorter_mm=limits["buckling_mm"] + 5, longer_mm=limits["yield_mm"] - 1)]
            found = r.brace_deformations(run, rows)
        self.assertEqual([(c, s, m) for c, s, m, _, _ in found], [("brace_shortening", "13", "1238"), ("brace_extension", "13", "1238"), ("brace_fracture", "13", "1238")])
        self.assertAlmostEqual(found[0][3], 5)
        self.assertAlmostEqual(found[0][4], limits["shortening_mm"])
        self.assertEqual(found[1][3], 0)                                         # below yield
        self.assertAlmostEqual(found[2][3], rows[0]["shorter_mm"] + rows[0]["longer_mm"])          # the whole way, both directions
        self.assertAlmostEqual(found[2][4], limits["fracture_range_mm"])

    def test_the_limit_uses_the_clear_length_of_the_design(self):
        """The part of the centre line inside the beams cannot shorten, ANSI/AISC 342-22 §C3.3a.1, p. 32: end to end of the brace."""
        area = .35 ** 2 - .318 ** 2
        card = dict(source="1232", width_m=.35, wall_m=.016, length_m=4.841, yield_kN=345000 * area, buckling_kN=.9 * 345000 * area)
        design = dict(braces=[dict(brace="1232", length_m=4.841, effective_length_m=3.567)])
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Buckling_Braces.json").write_text(json.dumps(dict(braces=[card])))
            run, rows = dict(data=Path(folder)), [dict(storey="13", brace="1232", shorter_mm=20., longer_mm=0.)]
            self.assertEqual(r.brace_limits(run, design)["1232"]["length_m"], 3.567)
            strict, loose = (r.brace_deformations(run, rows, d)[0] for d in (design, dict(braces=[])))
        self.assertGreater(strict[3] / strict[4], loose[3] / loose[4])

    def test_a_run_without_buckling_braces_gives_no_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(r.brace_deformations(dict(data=Path(folder)), []), [])


class SizingValueTests(unittest.TestCase):
    """Recorded forces that had no check: the plate itself, the coupling beam shear and the column axial force."""

    def test_the_plate_is_checked_for_its_own_shear_in_every_cut_of_a_pier(self):
        with tempfile.TemporaryDirectory() as folder:
            cuts = [dict(pier="P", z_m=0., plate_shear_kN=[-3000., 2000.]), dict(pier="P", z_m=2., plate_shear_kN=[-100., 4000.]), dict(pier="N", z_m=0., plate_shear_kN=[0., 0.])]
            (Path(folder) / "Wall_Pier_Section_Forces.json").write_text(json.dumps(dict(cuts=cuts)))
            walls = [dict(pier="P", length_mm=2000., plate_mm=36.), dict(pier="N", length_mm=2000., plate_mm=None)]
            run = dict(data=Path(folder), index=dict(storey_base_z_m=[0., 4.]), members=None)
            (check, storey, pier, force, strength), = r.plate_forces(run, dict(walls=walls))
        self.assertEqual((check, storey, pier, force), ("plate_shear", 1, "P", 4000.))
        self.assertAlmostEqual(strength, .9 * .6 * 345 * 2000 * 36 / 1e3)
        self.assertEqual(r.plate_forces(dict(data=Path("none"), index=None, members=None), dict(walls=[])), [])

    def test_axial_force_bending_and_shear_of_the_plate_count_at_the_same_time(self):
        import numpy as np
        area, yielding = 2000. * 36., 1.1 * 345.        # expected yield, AISC 341-22 Table A3.2
        forces = np.zeros((3, 1, 3))
        forces[0, 0] = (0., yielding * area / 1e3, 0.)                          # all of the axial strength
        forces[1, 0] = (0., 0., .5 * yielding * 36 * 2000 ** 2 / 4 / 1e6)       # half of the bending strength, at another time
        members = mock.Mock(index=dict(groups=[dict(category="PIER")]))
        members.group.return_value = (["P@0"], ["V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm"], forces)
        run = dict(data=Path("none"), index=dict(storey_base_z_m=[0.]), members=members)
        (check, _, pier, use, limit), = r.plate_forces(run, dict(walls=[dict(pier="P_Z0-2_X6-8", length_mm=2000., plate_mm=36.), dict(pier="P", length_mm=2000., plate_mm=36.)]))
        self.assertEqual((check, pier, limit), ("plate_use", "P", 1.))
        self.assertAlmostEqual(use, 1.)
        self.assertTrue(r.CHECKS["plate_use"].side and not r.CHECKS["plate_shear"].side and not r.CHECKS["plate_strain"].side)

    def test_the_plate_is_judged_by_the_vertical_strain_of_the_wall_around_it(self):
        """Steel does not fail when it yields. The limits are those of the wall: 0.005 where it is pressed and 0.01 where it is pulled."""
        import numpy as np
        peaks = np.zeros((3, 2, 32))
        peaks[0, 0, 1], peaks[1, 0, 9] = -.0019, .0021           # least and largest vertical strain of two Gauss points of the first plate
        peaks[0, 1, 1], peaks[1, 1, 17] = -.0001, .0060
        row = dict(tags=[8000000, 8000001], file="Wall_Plate_Peak_Strain.out")
        run = dict(data=Path("none"), index=dict(native=[row]))
        shells = {0: ("P", 1, 1., 1.), 1: ("Q", 2, 1., 1.)}
        with mock.patch("components.nonlinear_time_history.full_recorders.read_peaks", return_value=(row, peaks)):
            found = {(pier, storey): (check, strain, limit) for check, storey, pier, strain, limit in r.plate_strains(run, shells)}
        self.assertEqual(found, {("P", 1): ("plate_strain", .0019, .005), ("Q", 2): ("plate_strain", .0060, .01)})
        self.assertEqual(r.plate_strains(dict(data=Path("none"), index=dict(native=[])), shells), [])

    def test_the_concrete_is_judged_by_the_shear_that_it_carries(self):
        """Plate and concrete share the shear at every instant. The two peaks do not meet."""
        import numpy as np
        from components.nonlinear_time_history import aci_wall_shear
        forces = np.zeros((2, 1, 2))
        forces[0, 0], forces[1, 0] = (9000., 3000.), (-8000., 0.)
        members = mock.Mock(index=dict(groups=[dict(category="PIER")]))
        members.group.return_value = (["P@4"], ["V_kN", "V_PLATE_kN"], forces)
        run = dict(index=dict(storey_base_z_m=[0., 4.]), members=members)
        wall = dict(pier="P", length_mm=2000., thickness_mm=600., plate_mm=36., fck_MPa=45., horizontal_ratio=.0105)
        (check, storey, pier, stress, limit), = r.concrete_share(run, dict(steel_fy_MPa=550., walls=[wall]))
        self.assertEqual((check, storey, pier), ("wall_concrete_share", 2, "P"))
        self.assertAlmostEqual(stress, 8000e3 / (2000 * 564))
        self.assertAlmostEqual(limit, aci_wall_shear.limit(45., 550., .0105, single=True).expected)
        self.assertTrue(r.CHECKS["wall_concrete_share"].side)
        self.assertEqual(r.concrete_share(run, dict(steel_fy_MPa=550., walls=[dict(wall, plate_mm=None)])), [])


class ExpectedShearTests(unittest.TestCase):
    """Hoop confinement does not raise a shear strength. The real strength without safety factors does show the reserve."""

    def test_the_expected_shear_strength_is_that_of_aci(self):
        """The hoops carry all of the shear, because the concrete of a yielding end does not count."""
        made = dict(design(), steel_fy_MPa=550.)
        beam, column = made["beams"][0], made["columns"][0]
        beam.update(depth_mm=1150., width_mm=950., fck_MPa=45., top_effective_mm=1085., bottom_effective_mm=1060., hoops=dict(HOOPS, provided_mm2_per_m=8042.5))
        column.update(fck_MPa=45.)                               # 1,100 mm wide, effective depth 1,000 mm
        psi = 4.4482216152605 / 25.4 ** 2
        root = (1.3 * 36 * psi) ** .5
        found = r.expected_shear_strengths(made)
        self.assertAlmostEqual(found[100008], 8.0425 * 550 * 1060 / 1e3, places=3)
        self.assertAlmostEqual(found[100003], 2. * 550 * 1000 / 1e3, places=3)
        beam["hoops"].update(provided_mm2_per_m=30000.)          # more hoops do not help once the concrete struts crush
        self.assertAlmostEqual(r.expected_shear_strengths(made)[100008], 10 * root * 950 * 1060 / 1e3, places=3)

    def test_the_real_strength_decides_and_the_design_strength_informs(self):
        """User rule of 31 December 2026: factors of nonlinear runs use the strength that a member really has."""
        self.assertFalse(any(r.CHECKS[k].side for k in ("beam_shear_expected", "column_shear_expected")))
        self.assertTrue(all(r.CHECKS[k].side and "reference" in r.CHECKS[k].basis.lower() for k in ("beam_shear", "beam_shear_torsion", "column_shear")))

    def test_a_column_is_compared_with_the_axial_limit_as_a_side_value(self):
        frames = mock.Mock(rows=[dict(element=r.FRAME_TAG + 2, storey=1, member="7", compression_kN=20000.), dict(element=5, storey=1, member="x", compression_kN=1.)])
        found = r.column_axial(frames, dict(columns=[dict(segment=2, size_mm=1300., fck_MPa=45.)]))
        self.assertEqual(found, [("column_axial", 1, "7", 20000., .4 * 45. * 1300. ** 2 / 1e3)])
        self.assertTrue(r.CHECKS["column_axial"].side and r.CHECKS["coupling_shear"].side)


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.runs = [dict(layout="M1", event=e, rows=[row("wall_shear", u, 3), row("wall_shear", v, 9, "b")])
                     for e, u, v in (("Kobe", .8, .6), ("Landers", .5, 1.2), ("Gorkha", .2, .1))]

    def test_largest_and_mean_of_the_records_with_the_place_of_the_largest(self):
        found = r.envelope(self.runs)["M1", "wall_shear"]
        self.assertEqual((found["max"], found["event"], found["storey"], found["member"]), (1.2, "Landers", 9, "b"))
        self.assertEqual(found["records"], 3)

    def test_the_mean_belongs_to_one_member(self):
        """NBC 105:2025 §9.3.3 takes the average of a response quantity. The worst pier changes from record to record, so its peaks are not one quantity."""
        found = r.envelope(self.runs)["M1", "wall_shear"]
        self.assertAlmostEqual(found["mean"], (.6 + 1.2 + .1) / 3)
        self.assertEqual((found["mean_storey"], found["mean_member"]), (9, "b"))

    def test_several_places_on_one_member_count_with_the_largest(self):
        runs = [dict(layout="M1", event=e, rows=[row("beam_core", u, 3), row("beam_core", v, 3)]) for e, u, v in (("Kobe", .8, .6), ("Landers", .2, .4))]
        self.assertAlmostEqual(r.envelope(runs)["M1", "beam_core"]["mean"], .6)

    def test_nbc_judges_the_mean_only_above_seven_records(self):
        self.assertEqual(r.deciding(dict(max=1.2, mean=.7, records=7)), 1.2)
        self.assertEqual(r.deciding(dict(max=1.2, mean=.7, records=8)), .7)

    def test_storeys_hold_the_largest_of_all_records(self):
        self.assertEqual(r.storeys(self.runs, "wall_shear"), {"M1": {3: .8, 9: 1.2}})

    def test_a_member_kind_that_a_layout_does_not_have_is_left_out(self):
        self.assertNotIn(("M1", "brace_tension"), r.envelope(self.runs))


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def run_folder(self, name, stamp, model="now", **plan):
        folder = self.root / "M1" / r.report_folder.NONLINEAR / name
        folder.mkdir(parents=True)
        plan = dict(level="NONLINEAR_RC", event="Kobe", orientation="XY", limit_state="ULS", duration_s=6.1, start_s=1.6, peak_window=True) | plan
        (folder / "Inputs.json").write_text(json.dumps(dict(layout="M1", model_sha256=model, plan=plan)))
        done = folder / "Completed.json"
        done.write_text("{}")
        os.utime(done, (stamp, stamp))
        return folder

    def test_the_newest_finished_peak_trial_of_the_present_model_is_used(self):
        self.run_folder("old", 1)
        new = self.run_folder("new", 2)
        self.run_folder("other_model", 3, model="before")
        self.run_folder("one_second", 4, peak_window=False, duration_s=1.0)
        self.run_folder("elastic", 5, level="ELASTIC_TOWER")
        (self.run_folder("stopped", 6) / "Completed.json").unlink()
        self.assertEqual(r.runs_of(self.root / "M1", "now"), {("Kobe", "XY", 1): new})

    def test_both_pieces_of_a_record_are_read_until_a_full_record_replaces_them(self):
        first, second = self.run_folder("first", 1), self.run_folder("second", 2, peak_part=2, start_s=26.5)
        self.assertEqual(r.runs_of(self.root / "M1", "now"), {("Kobe", "XY", 1): first, ("Kobe", "XY", 2): second})
        full = self.run_folder("full", 3, peak_window=False, duration_s=0.0, start_s=0.0)
        self.assertEqual(r.runs_of(self.root / "M1", "now"), {("Kobe", "XY", 0): full})


class SizeTests(unittest.TestCase):
    def test_sizes_are_read_from_the_design(self):
        found = r.sizes(dict(beams=[dict(width_mm=480., depth_mm=1000.)] * 2, columns=[dict(size_mm=1250.), dict(size_mm=1100.)], walls=[dict(thickness_mm=600.)],
                             coupling_beams=[dict(thickness_m=.6, depth_m=1.5)], braces=[dict(section="400*400*16 SHS")], slabs=[dict(thickness_mm=140.)],
                             dampers=[dict(Cd=5200, alpha=.4)]))
        self.assertEqual(found, {"Beams": "480 × 1,000 mm", "Columns": "1,100 and 1,250 mm square", "Walls": "600 mm", "Coupling beams": "600 × 1,500 mm",
                                 "Braces": "400*400*16 SHS", "Slabs": "140 mm", "Dampers": "Cd 5,200 kN(s/m)^0.4"})

    def test_the_steel_plate_of_the_walls_is_named(self):
        walls = [dict(thickness_mm=600., plate_mm=28.), dict(thickness_mm=600., plate_mm=0.)]
        found = lambda walls: r.sizes(dict(beams=[], columns=[], walls=walls, coupling_beams=[], braces=[], slabs=[]))["Walls"]
        self.assertEqual(found(walls), "600 mm, steel plate 0 and 28 mm")
        self.assertEqual(found(walls[:1]), "600 mm, steel plate 28 mm")
        self.assertEqual(found(walls[1:]), "600 mm")

    def test_a_kind_without_members_has_no_size(self):
        self.assertNotIn("Braces", r.sizes(dict(beams=[], columns=[], walls=[], coupling_beams=[], braces=[], slabs=[])))

    def test_verdict_names_the_records_above_the_limit(self):
        row = dict(records=8, max=.9, mean=.6, by_event=dict(Kobe=.9))
        self.assertEqual(r.verdict(row), "Enough in every record")
        row = dict(records=8, max=1.2, mean=.8, by_event=dict(Kobe=1.2, Landers=.8, Gorkha=1.1))
        self.assertEqual(r.verdict(row), "Mean of the records is enough. Above the limit in Kobe, Gorkha")
        self.assertEqual(r.verdict(dict(row, records=7)), "Above the limit in Kobe, Gorkha")
        self.assertEqual(r.verdict(dict(row, mean=1.05)), "Above the limit in Kobe, Gorkha")

    def test_side_values_are_named(self):
        """A rule of the linear design or a strength without the plate informs, but another check decides."""
        self.assertEqual({k for k, c in r.CHECKS.items() if c.side}, {"wall_shear", "wall_shear_storey_concrete", "wall_shear_pier_concrete", "wall_bars_concrete", "brace_tension", "brace_compression", "brace_fracture",
                                                                              "column_axial", "coupling_shear", "plate_use", "beam_shear", "beam_shear_torsion", "column_shear", "wall_concrete_share"})
        row = dict(records=8, max=1.2, mean=.8, by_event=dict(Kobe=1.2))
        self.assertEqual(r.verdict(row, side=True), "Side value. Above the limit in Kobe")
        self.assertEqual(r.verdict(dict(row, max=.9), side=True), "Side value. Enough in every record")


class ReportTests(unittest.TestCase):
    def test_tables_figures_workbook_and_report_are_written_once(self):
        import openpyxl

        runs = [dict(layout=m, event=e, orientation="XY", start_s=1.6, duration_s=6.1, full_record=False, status="COMPLETED_TRUNCATED_TRIAL", energy_error=.001, folder=f"{m}_{e}",
                     base_shear_X_kN=1., base_shear_Y_kN=2., roof_X_mm=3., roof_Y_mm=4.,
                     rows=[row("wall_shear", u * k, k) for k in (1, 2)] + [row("drift", .1 * k, k) for k in (1, 2)] + ([row("brace_tension", .7, 1)] if m == "M1" else []))
                for m in ("M0", "M1") for e, u in (("Kobe", .6), ("Landers", .3))]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "Records"
            r.write(runs, {"M0": {"Walls": "600 mm"}, "M1": {"Walls": "600 mm", "Braces": "SHS"}}, target)
            names = {p.name for p in target.iterdir()}
            self.assertLessEqual({"Record_Demands.xlsx", "Record_Demands.docx", "Record_Demands.csv", "01_Largest_Use.png", "02_Mean_Use.png", "03_Wall_Shear_by_Storey.png",
                                  "04_Drift_by_Storey.png", "05_Governing_Record.png"}, names)
            book = openpyxl.load_workbook(target / "Record_Demands.xlsx")
            self.assertEqual(book.sheetnames, ["Summary", "Sizes", "By record", "By storey", "Runs"])
            self.assertIn("sizing trial", " ".join(str(c.value) for c in book["Summary"]["A"][:3]))
            with self.assertRaises(FileExistsError):
                r.write(runs, {}, target)

    def test_only_a_deciding_check_above_the_limit_gets_a_frame(self):
        """A side value above 1 is no failure, so the figure names it and leaves it without a frame."""
        figure = r._grid(["wall_shear_pier", "wall_shear_pier_concrete"], ["M1"], lambda c, m: 1.4)
        ax, = figure.axes
        self.assertEqual(len(ax.patches), 1)
        self.assertEqual([t.get_text().endswith("(side value)") for t in ax.get_yticklabels()], [False, True])

    def test_the_legend_stays_inside_the_figure_and_clear_of_the_footer(self):
        for count in (1, 2, 4, 7):
            runs = [dict(layout=f"M{m}", event="Kobe", rows=[row("wall_shear", .3 * k, k) for k in (1, 2, 3)]) for m in range(count)]
            figure = r._captioned(r._by_storey(runs, "wall_shear", 1., "Shear stress / limit", 1.), "Shear stress of the whole walls")
            figure.canvas.draw()
            pen = figure.canvas.get_renderer()
            box = figure.legends[0].get_window_extent(pen)
            others = [figure._supxlabel.get_window_extent(pen), figure._suptitle.get_window_extent(pen), *(a.get_tightbbox(pen) for a in figure.axes if a.axison)]
            with self.subTest(layouts=count):
                self.assertFalse([o for o in others if box.overlaps(o)])
                self.assertGreaterEqual(box.x0, 0)
                self.assertLessEqual(box.x1, figure.bbox.x1)


if __name__ == "__main__":
    unittest.main()
