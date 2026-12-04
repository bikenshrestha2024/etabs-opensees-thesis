"""Analytical sign/axis fixtures, not native building force equivalence."""
import unittest
from components.validation import result_interpretation as ri

IDENTITY = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))
POINT = (0.55, 0., 0.)
CSI = (11., 2., -3., 4., 5., 6.)
PHYSICAL = (11., 2., -3., 4., -5., 6.)


class FrameEndSectionTests(unittest.TestCase):
    def compare(self, **changes):
        args = dict(etabs_values=CSI, etabs_axes=IDENTITY, etabs_xyz_m=POINT,
                    opensees_local_force=tuple(-v for v in PHYSICAL) + PHYSICAL,
                    opensees_axes=IDENTITY, opensees_xyz_m=POINT, end="I",
                    element_type="ElasticBeam3d", units="kN-m",
                    same_section_verified=True)
        args.update(changes)
        return ri.compare_frame_end_section(**args)

    def test_csi_bending_and_both_end_faces(self):
        for end in ("I", "J"):
            result = self.compare(end=end)
            self.assertEqual(result["etabs_global"], list(PHYSICAL))
            self.assertEqual(result["opensees_global"], list(PHYSICAL))
            self.assertEqual(result["difference"], [0.] * 6)
            self.assertEqual(result["engineering_acceptance"], "NOT_CERTIFIED")

    def test_rotated_transverse_axes(self):
        axes = ((1., 0., 0.), (0., 0., 1.), (0., -1., 0.))
        local = (11., -3., -2., 4., 6., 5.)
        result = self.compare(opensees_axes=axes, end="J",
                              opensees_local_force=tuple(-v for v in local) + local)
        self.assertEqual(result["difference"], [0.] * 6)

    def test_reversed_element_axis_and_face(self):
        axes = ((-1., 0., 0.), (0., 1., 0.), (0., 0., -1.))
        local = (11., -2., -3., 4., 5., 6.)
        result = self.compare(opensees_axes=axes, end="J",
                              opensees_local_force=tuple(-v for v in local) + local)
        self.assertEqual(result["difference"], [0.] * 6)

    def test_offsets_are_not_silently_translated(self):
        with self.assertRaisesRegex(ValueError, "physical section"):
            self.compare(opensees_xyz_m=(0., 0., 0.))

    def test_invalid_bases_and_nonparallel_axis(self):
        for axes in (((1., 0., 0.), (0., 1., 0.), (0., 0., -1.)),
                     ((2., 0., 0.), (0., 1., 0.), (0., 0., 1.)),
                     ((0., 1., 0.), (-1., 0., 0.), (0., 0., 1.))):
            with self.subTest(axes=axes), self.assertRaises(ValueError):
                self.compare(opensees_axes=axes)

    def test_requires_reviewed_section_response_and_units(self):
        for change in (dict(same_section_verified="true"), dict(same_section_verified=False),
                       dict(element_type="ShellMITC4"), dict(units="N-mm"), dict(end="MID"),
                       dict(etabs_values=(True, 2., -3., 4., 5., 6.)),
                       dict(etabs_values=(float("nan"), 2., -3., 4., 5., 6.)),
                       dict(opensees_local_force=[0.] * 6)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.compare(**change)

    def test_nonzero_difference_is_retained(self):
        result = self.compare(etabs_values=(10., 2., -3., 4., 5., 6.))
        self.assertEqual(result["difference"], [1., 0., 0., 0., 0., 0.])
        self.assertEqual(result["engineering_acceptance"], "NOT_CERTIFIED")


if __name__ == "__main__":
    unittest.main()
