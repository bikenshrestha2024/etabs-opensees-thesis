"""Elastic lintel candidate switch: default off, validated factor, 100 listed objects.

[REF docs/source/components/model/assembly.py.md]
"""
import json
import os
import unittest
from pathlib import Path

from components.model.assembly import lintel_elastic_candidate_factors

ROOT = Path(__file__).resolve().parents[1]


class LintelElasticCandidateTests(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.pop("OPENSEES_LINTEL_ELASTIC_FACTOR", None)

    def tearDown(self):
        os.environ.pop("OPENSEES_LINTEL_ELASTIC_FACTOR", None)
        if self.saved is not None:
            os.environ["OPENSEES_LINTEL_ELASTIC_FACTOR"] = self.saved

    def test_default_off(self):
        self.assertEqual(lintel_elastic_candidate_factors(), {})

    def test_factor_applies_to_listed_objects(self):
        os.environ["OPENSEES_LINTEL_ELASTIC_FACTOR"] = "0.15"
        factors = lintel_elastic_candidate_factors()
        listed = json.loads((ROOT / "engineering/model_candidates/lintel_wall_objects.json").read_text(encoding="utf-8"))
        self.assertEqual(len(factors), 100)
        self.assertEqual(set(factors), {str(o["id"]) for o in listed["objects"]})
        self.assertEqual(set(factors.values()), {0.15})
        self.assertEqual({o["bay"] for o in listed["objects"]}, {"W21", "W22", "W37", "W42"})

    def test_invalid_factor_rejected(self):
        for bad in ("0", "-0.2", "1.5", "abc"):
            os.environ["OPENSEES_LINTEL_ELASTIC_FACTOR"] = bad
            with self.assertRaises(ValueError):
                lintel_elastic_candidate_factors()


if __name__ == "__main__":
    unittest.main()
