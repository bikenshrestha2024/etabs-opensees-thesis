"""Synthetic checks for archived M6 load inventories, without a solver."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.kobe_recovery import m6_mass_inventory as inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name)
        self.load = root / "Load_Path"
        links, frames, ledger, members, groups = [], [], [], [], {}
        for group, level, axis, count in [
            ("C", 13, "X", 8),
            ("D", 13, "Y", 12),
            ("E", 25, "X", 8),
            ("F", 25, "Y", 12),
        ]:
            cell = "Sizing!" + group
            groups[group] = {
                "inputs": {
                    cell + "13": "HSS",
                    cell + "17": 20870,
                    cell + "49": 20000,
                    cell + "50": 7000,
                }
            }
            for _ in range(count):
                tag = len(links) + 1
                frame = str(tag)
                nodes = [2 * tag, 2 * tag + 1]
                links.append(
                    {
                        "level": level,
                        "axis": axis,
                        "group": group,
                        "bay": "A",
                        "solver_tag": tag,
                        "export_tag": tag,
                        "source_frame": frame,
                        "nodes": nodes,
                        "chord_mm": 7000,
                    }
                )
                frames.append(
                    {
                        "object": frame,
                        "category": "BRACE",
                        "length": 7,
                        "nodes": nodes,
                        "properties": {"section": "tube", "A": 0.02, "weight": 75},
                    }
                )
                members.append(
                    {
                        "source_frame": frame,
                        "tag": tag,
                        "kind": "FVD",
                        "storey": level,
                        "i": nodes[0],
                        "j": nodes[1],
                        "i_host": "wall",
                        "j_host": "column",
                        "original_weight_kN": 10.5,
                    }
                )
                for node in nodes:
                    ledger.append(
                        {
                            "source": "FRAME:" + frame,
                            "component": "self_weight_brace",
                            "node": node,
                            "pattern": "Self Weight",
                            "downward_kN": 5.25,
                        }
                    )
        model = root / "XY_02" / inventory.MODEL
        self.save(model, {"frames": frames, "load_provenance": ledger})
        digest = hashlib.sha256(model.read_bytes()).hexdigest()
        self.save(
            self.load / "Diagonal.json",
            {
                "fingerprints": {inventory.MODEL: digest},
                "original_weight_kN": {"FVD": 420},
            },
        )
        self.save(
            root / "Sizing/Sensitivity/Extender.json",
            {"cb_mm": 1575, "cases": [{"label": "Clearance only", "length_mm": 5425}]},
        )
        metadata = {"model_sha256": digest, "workbook_sha256": "a" * 64, "links": links}
        self.save(root / "Sizing/Plan.json", dict(metadata, groups=groups))
        selected = {
            k: {
                "force_limit_kN": 3000,
                "travel_limit_mm": 125,
                "Cd": 5471,
                "alpha": 0.4,
            }
            for k in groups
        }
        for path in (root / "XY_02", root / "YX", self.load / "SharedPair/XY"):
            self.save(path / inventory.ASSIGN, dict(metadata, selected=selected))
        self.members = members
        self.path = self.load / "Diagonal_Members.csv"
        self.write_members()

    @staticmethod
    def save(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content), encoding="utf-8")

    def write_members(self):
        with self.path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, list(self.members[0]))
            writer.writeheader()
            writer.writerows(self.members)

    def test_proxy_replacement_and_exclusive_csv(self):
        rows = inventory.inventory(self.root)
        self.assertEqual(len(rows), 40)
        row = rows[0]
        self.assertAlmostEqual(row["proxy_kN"], 10.5)
        self.assertAlmostEqual(row["damper_minus_proxy_kN"], 975 * 0.00981 - 10.5)
        steel = 5.425 * 0.02 * 7850
        self.assertAlmostEqual(row["rough_hss_kg"], steel)
        self.assertAlmostEqual(
            row["damper_plus_rough_hss_minus_proxy_kN"], (975 + steel) * 0.00981 - 10.5
        )
        self.assertEqual(row["other_hardware_kg"], "UNKNOWN")
        path = self.root / "fresh.csv"
        inventory.write_csv(path, rows)
        inventory.verify_csv(path, rows)
        with self.assertRaises(FileExistsError):
            inventory.write_csv(path, rows)
        path.write_text("wrong", encoding="utf-8")
        with self.assertRaises(ValueError):
            inventory.verify_csv(path, rows)

    def test_duplicate_member(self):
        self.members.append(self.members[0])
        self.write_members()
        with self.assertRaisesRegex(ValueError, "devices"):
            inventory.inventory(self.root)

    def test_changed_weight(self):
        self.members[0]["original_weight_kN"] = 11
        self.write_members()
        with self.assertRaisesRegex(ValueError, "Weight ledger"):
            inventory.inventory(self.root)

    def test_empty_selection(self):
        path = self.load / "SharedPair/XY" / inventory.ASSIGN
        self.save(path, dict(inventory.read(path), selected={}))
        with self.assertRaisesRegex(ValueError, "selection"):
            inventory.inventory(self.root)

    def test_model_changed(self):
        path = self.root / "XY_02" / inventory.MODEL
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Different model"):
            inventory.inventory(self.root)

    def test_changed_clearance(self):
        path = self.root / "Sizing/Sensitivity/Extender.json"
        clearance = inventory.read(path)
        clearance["cases"][0]["length_mm"] += 1
        self.save(path, clearance)
        with self.assertRaisesRegex(ValueError, "length"):
            inventory.inventory(self.root)

    def test_wrong_hosts(self):
        self.members[0]["i_host"] = "column"
        self.write_members()
        with self.assertRaisesRegex(ValueError, "Host mismatch"):
            inventory.inventory(self.root)

    def test_wrong_assignment_workbook(self):
        path = self.root / "YX" / inventory.ASSIGN
        self.save(path, dict(inventory.read(path), workbook_sha256="b" * 64))
        with self.assertRaisesRegex(ValueError, "selection"):
            inventory.inventory(self.root)
