"""L094 Kolozvari et al. 2019 (Sections 5.2.1, 5.2.3): the source-purity ledger note and a pair accessor read the register.
[REF docs/source/components/nonlinear_time_history/source_purity.py.md]
[REF L094 doi:10.1007/s10518-019-00658-5 Sections 5.2.1 and 5.2.3]
The old hard-coded note text is repeated here as a literal and compared with ==, so any change of the ledger output fails. The wall card stays PEER 2015/12."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import source_purity as sp  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

OLD_NOTE = ("Kolozvari 2019 (L094) values are recorded in verified_source_values but are NOT applied; "
            "the wall card is PEER 2015/12 (FSAM nu 0.8 vs 1.0 in L094).")


class SourcePurityReadsTheRegister(unittest.TestCase):
    def test_ledger_note_is_character_identical_to_the_old_literal(self):
        for basis in ("PEER_2015_12_SINGLE_SOURCE", "M30_FE500_SENSITIVITY"):
            self.assertIn(OLD_NOTE, sp.assess(basis=basis)["notes"])

    def test_pairs(self):
        p = sp.wall_card_vs_kolozvari2019()
        self.assertEqual(p["fsam_nu_or_eta"], (0.8, 1.0))
        self.assertEqual(p["fsam_alpha"], (0.01, 0.01))
        self.assertEqual(p["steelmpf_a2"], (0.0015, 0.15))

    def test_differences_are_the_documented_ones(self):
        p = sp.wall_card_vs_kolozvari2019()
        differing = sorted(k for k, (a, b) in p.items() if a != b)
        self.assertEqual(differing, ["fsam_nu_or_eta", "steelmpf_a2"])

    def test_register_values_are_the_printed_ones(self):
        self.assertEqual([vsv.value(k) for k in ("kolozvari2019.fsam.eta_slender", "kolozvari2019.fsam.alpha_slender", "kolozvari2019.fsam.eta_squat",
                                                 "kolozvari2019.fsam.alpha_squat", "kolozvari2019.steel.a2_default", "kolozvari2019.steel.a2_RW2_TW2")],
                         [1.0, 0.01, 0.35, 0.001, 0.15, 0.0015])

    def test_keys_read_and_wall_card_unchanged(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            sp.assess(basis="PEER_2015_12_SINGLE_SOURCE")
        for key in ("kolozvari2019.fsam.eta_slender", "peer_b3.fsam.nu"):
            self.assertIn(key, seen)
        rows = {r["component"]: r for r in sp.assess(basis="PEER_2015_12_SINGLE_SOURCE")["components"]}
        wall = rows["wall panel (ConcreteCM, SteelMPF, FSAM, web rho)"]
        self.assertEqual(wall["sources"], [sp.PEER])
        self.assertFalse(wall["mixed"])


if __name__ == "__main__":
    unittest.main()
