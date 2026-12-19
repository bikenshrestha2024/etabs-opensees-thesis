"""Small checks of the roof corner load and recorder conventions."""

import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.kobe_recovery.m6_corner_trial import axial, floor_patch, vertical_forces


class CornerTrialTests(unittest.TestCase):
    def test_slab_patch_counts_tributary_mass_once_per_cell(self):
        coords = {(18, 11): 4074, (19, 11): 12028, (19, 12): 12029, (18, 12): 2434, (19, 13): 13493}
        shells = []
        mapping = {}
        for obj, x0, y0, first in [("219", 16, 12, 501), ("220", 18, 10, 113383), ("263", 18, 12, 601)]:
            mapping["AREA:" + obj] = list(range(first, first + 4))
            for x in (x0, x0 + 1):
                for y in (y0, y0 + 1):
                    nodes = [
                        coords.setdefault(point, 100 + len(coords))
                        for point in [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
                    ]
                    shells.append(
                        {
                            "object": obj,
                            "category": "FLOOR",
                            "nodes": nodes,
                            "area": 1.0,
                            "properties": {"thickness": 0.15},
                        }
                    )
        trial = {"element": "ShellDKGQ", "bending_factor": 0.25}
        files = {
            "OpenSees_Complete_Model_Data_V118.json": {
                "shells": shells,
                "nodes": {str(node): [x, y, 91.2] for (x, y), node in coords.items()},
                "diaphragms": [{"slave_node_tags": list(coords.values())}] * 24,
                "nodal_mass": {"12028": 0.8, "13493": 0.8},
            },
            "OpenSees_Complete_Element_Map_V118.json": mapping,
            "Thin_Floor_Trial.json": trial,
            "Native_Assembly_And_Gravity.json": {"scope": {"slab_audit": trial}},
        }
        source = SimpleNamespace(read=lambda path: files[path.name])
        patch = floor_patch(source, Path("."))
        self.assertAlmostEqual(sum(patch.masses.values()), 12 * 0.8)
        self.assertAlmostEqual(patch.masses[2434], 0.6)
        self.assertAlmostEqual(patch.masses[12028], 0.8)
        trial["element"] = "ShellMITC4"
        with self.assertRaises(ValueError):
            floor_patch(source, Path("."))

    def test_cut_load_difference_follows_plan_position(self):
        top = SimpleNamespace(xyz={21: (0, 0, 8), 22: (1, 0, 8)}, loads={21: 4.0, 22: 6.0})
        low = SimpleNamespace(xyz={10: (1, 0, 4), 11: (0, 0, 4)}, loads={10: 9.0, 11: 12.0})
        self.assertEqual(axial([top]), top.loads)
        self.assertEqual(axial([top, low]), {21: 4.0, 22: 6.0, 10: 3.0, 11: 8.0})
        low.loads[10] = 5.0
        with self.assertRaises(ValueError):
            axial([top, low])

    def test_vertical_forces_reverse_at_upper_ends_and_reject_gaps(self):
        length = (6**2 + 3.8**2) ** 0.5
        links = []
        lines = ["element_tag,source_frame,time_s,device_kind,force_response_type,signed_force_kN"]
        for tag, n in enumerate([2433, 2434, 2533, 2534] * 2, 1):
            ends = [n, tag] if n < 2500 else [tag, n]
            links.append(
                {
                    "solver_tag": tag,
                    "source_frame": str(tag),
                    "level": 25,
                    "nodes": ends,
                    "chord_mm": 1000 * length,
                }
            )
            for t in (0, 1):
                lines.append(f"{tag},{tag},{t},FVD,basicForce,{10 * t}")

        def read(block):
            with (
                patch.object(Path, "read_text", return_value=json.dumps({"links": links})),
                patch.object(Path, "open", return_value=io.StringIO("\n".join(block))),
            ):
                return vertical_forces(Path("."), [0.0, 1.0])[0]

        loads = read(lines)
        self.assertAlmostEqual(loads[2434][1], 20 * 3.8 / length)
        self.assertAlmostEqual(loads[2534][1], -20 * 3.8 / length)
        with self.assertRaises(ValueError):
            read(lines[:-1])
