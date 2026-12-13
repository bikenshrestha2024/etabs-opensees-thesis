"""Pier demand screening: section from a synthetic C-shaped wall and the boundary stress bounds.

[REF docs/source/tools/pier_demand_from_etabs.py.md]
"""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import pier_demand_from_etabs as m


def model(path):
    nodes, shells, n = {}, [], [0]

    def node(x, y, z):
        n[0] += 1; nodes[str(n[0])] = [x, y, z]; return n[0]
    # one straight wall panel 4 m long along x at y = 0, 3 m high, 0.5 m thick
    a, b, c, d = node(0, 0, 0), node(4, 0, 0), node(4, 0, 3), node(0, 0, 3)
    shells.append(dict(object="1", category="SHEAR WALL", nodes=[a, b, c, d], properties=dict(thickness=0.5), area=12.0))
    path.write_text(json.dumps(dict(nodes=nodes, shells=shells)), encoding="utf-8")


class T(unittest.TestCase):
    def test_section_and_stress(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "m.json"; model(p)
            sec = m.pier_sections(p, set())
            s = sec["P1"]
            self.assertAlmostEqual(s["area_m2"], 2.0)
            self.assertAlmostEqual(s["iy_m4"], 0.5 * 4 ** 3 / 12, places=6)   # about the y axis (along-wall length 4 m)
            env = {("Story1", "P1"): dict(p_comp=2000.0, v2=0, v3=0, m2=0, m3=0, case="x")}
            r = m.boundary_check(env, sec, fck_mpa=40.0)[0]
            self.assertAlmostEqual(r["axial_only_mpa"], 1.0, places=6)
            self.assertFalse(r["boundary_required_even_at_lower_bound"])
            env2 = {("Story1", "P1"): dict(p_comp=2000.0, v2=0, v3=0, m2=0, m3=1.0e5, case="x")}
            r2 = m.boundary_check(env2, sec, fck_mpa=40.0)[0]
            self.assertGreater(r2["sigma_upper_mpa"], r2["sigma_lower_mpa"])


if __name__ == "__main__":
    unittest.main()
