"""ACI 318-25 Appendix A wall shear in SI units against the same rule worked out in inch-pound units. [REF docs/source/tests/test_aci_wall_shear.py.md]"""
import math
from pathlib import Path
import tempfile
import unittest

from components.nonlinear_time_history import aci_wall_shear as aci

# Unit definitions: 1 in = 25.4 mm and 1 lbf = 4.4482216152605 N, both exact.
INCH, POUND = 25.4, 4.4482216152605


def by_hand_in_us_units(fck_MPa, fy_MPa, length_mm, thickness_mm, bar_mm, spacing_mm, single):
    """Largest mean shear force in kN. Every step before the last one is in psi, inches and pounds, as the code prints it."""
    psi = POUND / INCH ** 2                                                     # MPa
    fc, fy = .8 * fck_MPa / psi, fy_MPa / psi
    fce = 1.3 * fc                                                              # Table A.9.1
    area = (length_mm / INCH) * (thickness_mm / INCH)                           # Acv, in2
    steel = 2 * math.pi / 4 * (bar_mm / INCH) ** 2 / ((thickness_mm / INCH) * (spacing_mm / INCH))
    vne = 1.5 * area * (2 * math.sqrt(fce) + steel * fy)                        # Eq. A.11.3.2.1, lb
    vne = min(vne, (15 if single else 12) * math.sqrt(fc) * area)               # §A.11.3.2.1.2, lb
    return .75 * .9 * vne / 1.3 * POUND / 1000                                  # 1.3 Q <= phi (0.9 Vne)


class UnitTests(unittest.TestCase):
    def test_si_and_inch_pound_calculations_give_the_same_force(self):
        for fck in (30., 45., 60., 80.):
            for bar, spacing in ((10., 250.), (20., 100.), (25., 125.)):
                for single in (False, True):
                    with self.subTest(fck=fck, bar=bar, single=single):
                        ratio = 2 * math.pi / 4 * bar ** 2 / (600. * spacing)
                        force = aci.limit(fck, 500., ratio, single=single).allowed * 2000. * 600. / 1000.          # MPa x mm2 = N
                        self.assertAlmostEqual(force / by_hand_in_us_units(fck, 500., 2000., 600., bar, spacing, single), 1., places=12)

    def test_the_pound_per_square_inch_is_exact(self):
        self.assertAlmostEqual(aci.PSI, 0.006894757293168, places=15)

    def test_coefficients_of_the_root_in_megapascals(self):
        """2, 8, 10, 12 and 15 √f'c in psi are 0.17, 0.66, 0.83, 1.00 and 1.25 √f'c in MPa."""
        self.assertEqual([round(aci.root_factor(k), 2) for k in (2, 8, 10, 12, 15)], [.17, .66, .83, 1.0, 1.25])


class LimitTests(unittest.TestCase):
    def test_concrete_decides_for_many_bars_and_bars_decide_for_few(self):
        many, few = aci.limit(45., 500., .0105), aci.limit(45., 500., .002)
        self.assertEqual((many.governs, few.governs), ("concrete", "bars"))
        self.assertAlmostEqual(many.allowed, 3.10, places=2)
        self.assertAlmostEqual(aci.limit(45., 500., .0105, single=True).allowed, 3.88, places=2)
        self.assertLess(few.allowed, many.allowed)

    def test_more_bars_do_not_help_once_the_concrete_decides(self):
        self.assertEqual(aci.limit(45., 500., .0105).allowed, aci.limit(45., 500., .02).allowed)

    def test_concrete_above_12000_psi_brings_no_more_shear_strength(self):
        """§18.10.4.1 stops at f'c = 12,000 psi, 82.7 MPa on cylinders."""
        self.assertEqual(aci.limit(110., 500., .03).allowed, aci.limit(120., 500., .03).allowed)

    def test_wrong_input_is_refused(self):
        for bad in ((0., 500., .01), (45., -1., .01), (45., 500., -.01), (float("nan"), 500., .01)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                aci.limit(*bad)


class RowTests(unittest.TestCase):
    PLANES = [dict(storey=1, plane="X6_Z0-2.3_X6-18", area=4.8, limit=.62 * 45 ** .5), dict(storey=1, plane="X12_Z0-2.3_X6-18", area=4.8, limit=.62 * 45 ** .5)]
    PIERS = [dict(storey=1, pier="X6_Z0-2.3_X6-8", shear_kN=7200., length_mm=2000., thickness_mm=600., limit=.62 * 45 ** .5),
             dict(storey=1, pier="X12_Z0-2.3_X6-8", shear_kN=None, length_mm=2000., thickness_mm=600., limit=.62 * 45 ** .5)]
    RATIOS = {"X6_Z0-2.3_X6-8": .010, "X12_Z0-2.3_X6-8": .008, "Y6_Z0-2.3_Y6-12": .002}

    def test_the_storey_force_is_checked_together_and_every_pier_by_itself(self):
        """Two walls share the storey force, so their peaks at different times do not add up."""
        storey, pier = aci.rows(self.PLANES, self.PIERS, {("X", 1): 28800.}, self.RATIOS, 500.)
        self.assertEqual((storey["scope"], storey["storey"], storey["member"]), ("STOREY", 1, "All X walls"))
        self.assertEqual((pier["scope"], pier["storey"], pier["member"]), ("PIER", 1, "X6_Z0-2.3_X6-8"))
        self.assertAlmostEqual(storey["stress_MPa"], 3.0)                         # 28,800 kN on 9.6 m2
        self.assertAlmostEqual(storey["limit_MPa"], aci.limit(45., 500., .008).allowed)
        self.assertAlmostEqual(pier["stress_MPa"], 6.0)                           # 7,200 kN on 2 x 0.6 m
        self.assertAlmostEqual(pier["limit_MPa"], aci.limit(45., 500., .010, single=True).allowed)
        self.assertAlmostEqual(pier["use"], pier["stress_MPa"] / pier["limit_MPa"])
        self.assertEqual(pier["decides"], "concrete")

    def test_walls_without_known_bars_are_left_out(self):
        self.assertEqual(aci.rows(self.PLANES, self.PIERS, {("X", 1): 28800.}, {}, 500.), [])

    def test_the_storey_shear_of_the_walls_is_the_largest_of_the_history(self):
        forces = dict(time_s=[0., .1], S1_walls_VX_kN=[1., -9.], S1_walls_VY_kN=[2., 4.], S2_walls_VX_kN=[3., -1.], S2_columns_VX_kN=[50., 60.])
        self.assertEqual(aci.storey_shears(forces), {("X", 1): 9., ("Y", 1): 4., ("X", 2): 3.})
        self.assertEqual(aci.storey_shears(None), {})

    def test_the_run_check_reads_the_saved_storey_forces(self):
        """The checks of a run hold forces in kN and stresses in MPa. The storey number comes from the height of the floor levels."""
        piers = [dict(pier=n, z_min_m=0., length_mm=2000., thickness_mm=600., shear_kN=v, stress_limit_MPa=.62 * 45 ** .5, horizontal_ratio=.0105)
                 for n, v in (("X6_Z0-2.3_X6-8", 7200.), ("X12_Z0-2.3_X6-8", 3600.))]
        planes = [dict(plane="X6_Z0-2.3_X6-18", z_min_m=0., net_area_m2=4.8, stress_limit_MPa=.62 * 45 ** .5),
                  dict(plane="X12_Z0-2.3_X6-18", z_min_m=0., net_area_m2=4.8, stress_limit_MPa=.62 * 45 ** .5)]
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual([r["scope"] for r in aci.run_rows(folder, piers, planes, 500., [0., 3.8])], ["PIER", "PIER"])      # no storey forces saved yet
            (Path(folder) / "Storey_Forces_History.csv").write_text("time_s,S1_walls_VX_kN\n0,0\n0.02,-28800\n0.04,1000\n")
            storey, first, second = aci.run_rows(folder, piers, planes, 500., [0., 3.8])
        self.assertAlmostEqual(storey["use"], 3.0 / aci.limit(45., 500., .0105).allowed)
        self.assertAlmostEqual(first["use"], 2 * second["use"])
        self.assertEqual(aci.highest([storey, first, second]), dict(STOREY=storey["use"], PIER=first["use"]))

    def test_a_plated_wall_can_also_be_judged_by_its_concrete_alone(self):
        """The side value shows what the wall would use without its plate, so the choice of the plate stays visible."""
        limits = dict(z_min_m=0., stress_limit_MPa=.62 * 45 ** .5)
        run = dict(index=dict(storey_base_z_m=[0., 3.8]), forces=dict(S1_walls_VX_kN=[0., -7200.]), plane_checks=[dict(limits, plane="X6_Z0-2.3_X6-18", net_area_m2=1.2)],
                   pier_checks=[dict(limits, pier="X6_Z0-2.3_X6-8", length_mm=2000., thickness_mm=600., shear_kN=7200.)])
        design = dict(steel_fy_MPa=500., walls=[dict(pier="X6_Z0-2.3_X6-8", horizontal_ratio=.0105, plate_mm=28.)])
        plated, concrete = aci.rows_of_design(design, run), aci.rows_of_design(design, run, plates=False)
        self.assertEqual([r["decides"] for r in plated], ["plate", "plate"])
        self.assertEqual([r["decides"] for r in concrete], ["concrete", "concrete"])
        self.assertAlmostEqual(concrete[1]["limit_MPa"], aci.limit(45., 500., .0105, single=True).allowed)
        self.assertGreater(concrete[1]["use"], plated[1]["use"])


if __name__ == "__main__":
    unittest.main()


def test_a_coupling_beam_with_diagonal_bars_may_reach_ten_root_fc():
    """ACI 318-25 §18.10.7.4 commentary, p. 365: 10 √f'c in psi, with φ 0.85 of §21.2.4.4, p. 435. M45 has f'c 36 MPa."""
    from components.nonlinear_time_history import aci_wall_shear

    assert abs(aci_wall_shear.coupling_beam_limit(45.) - .85 * .083036 * 10 * 6.) < .005
