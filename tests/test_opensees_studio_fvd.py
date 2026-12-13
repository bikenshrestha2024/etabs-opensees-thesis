"""[REF docs/source/components/ui/opensees_studio_fvd.py.md]"""
import json, shutil, tempfile, unittest
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace

import pytest

from components.ui import opensees_studio_fvd as f

ROOT = Path(__file__).resolve().parents[1]
LOT = ROOT / "engineering/proposals/fvd_tan2014_lot2_storey3_runperiod_SIGNED_TESTRUN/lot2_fvd_runperiod_SIGNED_TESTRUN_ONLY.json"


def _payload(ids):
    return {"frames": [{"object": str(i), "category": "BRACE", "nodes": [1, 2]} for i in ids]
            + [{"object": "7", "category": "COLUMN", "nodes": [1, 2]}]}


def test_linked_review_only_allows_audit_row_reordering(tmp_path):
    folders = [tmp_path / name for name in ("candidate", "display")]
    cases = []
    for index, folder in enumerate(folders):
        folder.mkdir()
        rows = [{"pattern": pattern} for pattern in ("Dead", "Live")]
        if index:
            rows.reverse()
        data = {
            "frames": [{"object": "12", "category": "BRACE", "nodes": [1, 2],
                        "properties": {"section": "SHS"}}],
            "single_count_self_weight_audit": {"etabs_pattern_rows": rows},
            "loads": [10.0],
        }
        model = json.dumps(data).encode()
        (folder / "OpenSees_Complete_Model_Data_V118.json").write_bytes(model)
        cases.append(SimpleNamespace(root=folder, payload=data, model_sha256=sha256(model).hexdigest(),
                                     config_sha256="c" * 64, source_edb_sha256=str(index) * 64))
    source, case = cases
    assignment = {"target": "FVD_MAXWELL", "parameters": {"K": 1, "Cd": 1, "alpha": 1},
                  "source_frame": "12", "source_nodes": [1, 2], "source_property": "SHS",
                  "source_model_sha256": source.model_sha256}
    original = json.dumps({"active": False, "assignments": {"SOLVER:100001": assignment}}).encode()
    override = source.root / f.OVERRIDES_FILE
    override.write_bytes(original)
    review = json.loads(f.link_fvd_review(case, source).read_bytes())
    assert review["active"] is False and review["studio_review_only"] is True
    assert review["source_edb_sha256"] != review["display_edb_sha256"]
    assert review["assignments"]["SOLVER:100001"]["source_model_sha256"] == case.model_sha256
    assert override.read_bytes() == original
    assert not (case.root / f.OVERRIDES_FILE).exists()
    case.payload["loads"] = [11.0]
    with pytest.raises(ValueError, match="different assembly"):
        f.link_fvd_review(case, source)


def test_fvd_locations_are_selectable_groups_with_no_device_substitution(tmp_path, monkeypatch):
    from components.ui.opensees_studio_project import write_case_project

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, payload={
        "nodes": {"1": [0, 0, 0], "2": [3, 0, 4]},
        "supports": {"1": [1] * 6},
        "frames": [{"nodes": [1, 2], "category": "BRACE", "object": "B1",
                    "properties": {"section": "SHS", "A": .02, "Iy": .002, "Iz": .002, "J": .004}}],
        "shells": [],
    })
    location = dict(solver_tag=100001, nodes=[1, 2], level=13, axis="X", bay="4-GH")
    monkeypatch.setattr(f, "studio_fvd_locations", lambda case: [location])
    expected = {"FVD locations · Storey 13 X": [100001], "FVD · Storey 13 · 4-GH": [100001]}
    tcl = write_case_project(case, ".ospj")
    model = json.loads(tcl.read_bytes())
    assert model["structure_groups"] == expected
    assert model["elements"][0]["kind"] == "beam"
    portable = write_case_project(case, ".osmodel")
    model = json.loads(portable.read_bytes())
    assert {group["name"]: group["element_ids"] for group in model["groups"]} == expected
    assert model["elements"][0]["type"] == "ElasticBeamColumn"
    trace = json.loads(portable.with_suffix(".materials.json").read_bytes())
    assert trace["fvd_placement_locations"] == [location]
    assert trace["fvd_reference_materials"] == []
    assert not (tmp_path / f.OVERRIDES_FILE).exists()


class StudioFvd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_no_file_is_empty(self):
        self.assertEqual(f.load_fvd_overrides(self.tmp), {})

    def test_signed_lot_loads_and_checks(self):
        shutil.copy(LOT, self.tmp / f.OVERRIDES_FILE)
        ov = f.load_fvd_overrides(self.tmp)
        self.assertEqual(len(ov), 20)
        report = f.check_fvd_integration(_payload(ov), ov)
        self.assertTrue(report["ok"], report["problems"])
        block = f.describe_fvd({"object": "1370"}, ov)
        self.assertEqual(block["alpha"], 1.0)
        self.assertTrue(block["weight_reviewed"])
        self.assertIsNone(f.describe_fvd({"object": "7"}, ov))

    def test_problems_are_reported(self):
        shutil.copy(LOT, self.tmp / f.OVERRIDES_FILE)
        ov = f.load_fvd_overrides(self.tmp)
        r = f.check_fvd_integration(_payload([]), ov)
        self.assertFalse(r["ok"])
        ov["1370"]["Cd"] = -1
        ov["1371"]["alpha"] = 1.4
        ov["1372"]["weight_reviewed"] = False
        r = f.check_fvd_integration(_payload(ov), ov)
        text = " ".join(r["problems"])
        self.assertIn("Cd", text); self.assertIn("above the literature bracket", text); self.assertIn("weight_reviewed", text)


if __name__ == "__main__":
    unittest.main()
