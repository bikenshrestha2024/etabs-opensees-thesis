"""GLP turning points report the cycle total of the protocol that was asked for."""
import unittest

from components.sections.devices import brb_glp_turning_points
from components.sections.verified_source_values import value


class GlpCyclesFollowSelectedProtocol(unittest.TestCase):
    def test_each_protocol_reads_its_own_table6_total(self):
        for protocol, key in (("GLP-1", "glp1"), ("GLP-2", "glp2")):
            out = brb_glp_turning_points(protocol, yield_strain=0.002, yielding_length_m=1.0)
            self.assertEqual(out["cycles"], int(value(f"aguaguina2019.table6.{key}.total_cycles")))

    def test_printed_total_is_fourteen_for_both(self):
        for protocol in ("GLP-1", "GLP-2"):
            out = brb_glp_turning_points(protocol, yield_strain=0.002, yielding_length_m=1.0)
            self.assertEqual(out["cycles"], 14)


if __name__ == "__main__":
    unittest.main()
