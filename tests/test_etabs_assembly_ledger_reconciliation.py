"""Tests of the V125 assembly-ledger reconciliation against ETABS joint reactions.

[REF docs/source/tests/test_etabs_assembly_ledger_reconciliation.py.md]
Fixtures are small enough to compute by hand: two 1.0 m square columns and a 6 m
beam of A = 0.48 m2 at gamma = 25 kN/m3 lose 0.5 m at each end, so the offset weight
is 2 x 0.48 x 25 x 0.5 = 12 kN. ``PinnedV125EvidenceTests`` reads the committed
evidence JSON. Passing is not native ETABS/OpenSees acceptance.
"""
import json
import tempfile
import unittest
from pathlib import Path

import openpyxl

from components.validation import etabs_assembly_ledger_reconciliation as rec
from tools import audit_etabs_assembly_ledger as cli

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "validation" / "20261128_V125_ASSEMBLY_LEDGER_RECONCILIATION.json"


def col(key, a, b, area=1.0):
    return {"key": key, "category": "COLUMN", "node_tags": [a, b], "properties": {"A": area}}


def beam(key, a, b, area=0.48):
    return {"key": key, "category": "BEAM", "node_tags": [a, b], "properties": {"A": area}}


# columns: nodes 1-2 at x=0, nodes 3-4 at x=6; beam 2 -> 5 -> 4 at z=3 (two segments)
NODES = {1: (0.0, 0.0, 0.0), 2: (0.0, 0.0, 3.0), 3: (6.0, 0.0, 0.0), 4: (6.0, 0.0, 3.0), 5: (3.0, 0.0, 3.0)}
ELEMS = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4), beam("FRAME:3", 2, 5), beam("FRAME:3", 5, 4)]


class OffsetWeightTests(unittest.TestCase):
    def test_straight_beam_between_two_columns(self):
        r = rec.beam_end_offset_weight(NODES, ELEMS)
        self.assertEqual((r["beam_objects"], r["beam_ends"], r["ends_at_column_joint"]), (1, 2, 2))
        self.assertAlmostEqual(r["total_offset_m"], 1.0, places=9)
        self.assertAlmostEqual(r["weight_kN"], 12.0, places=9)

    def test_diagonal_beam_offset_divided_by_max_direction_component(self):
        nodes = {1: (0, 0, 0), 2: (0, 0, 3), 3: (3, 4, 0), 4: (3, 4, 3)}
        elems = [col("F:1", 1, 2), col("F:2", 3, 4), beam("F:3", 2, 4)]
        r = rec.beam_end_offset_weight(nodes, elems)
        # direction (0.6, 0.8): 0.5 / 0.8 = 0.625 per end
        self.assertAlmostEqual(r["total_offset_m"], 1.25, places=9)
        self.assertAlmostEqual(r["weight_kN"], 15.0, places=9)

    def test_end_at_no_column_has_no_offset(self):
        nodes = {1: (0, 0, 0), 2: (0, 0, 3), 3: (6, 0, 3)}
        r = rec.beam_end_offset_weight(nodes, [col("F:1", 1, 2), beam("F:2", 2, 3)])
        self.assertEqual((r["beam_ends"], r["ends_at_column_joint"]), (2, 1))
        self.assertAlmostEqual(r["weight_kN"], 6.0, places=9)

    def test_brace_and_floor_elements_are_ignored(self):
        extra = [{"key": "F:9", "category": "BRACE", "node_tags": [2, 4], "properties": {"A": 0.02}}]
        r = rec.beam_end_offset_weight(NODES, ELEMS + extra)
        self.assertEqual(r["beam_objects"], 1)

    def test_coordinates_match_after_four_decimal_rounding(self):
        # beam end node 6 is distinct from column node 4: 6.00001 vs 6.0 match at 4 dp
        nodes = dict(NODES)
        nodes[6] = (6.00001, 0.0, 3.0)
        elems = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4), beam("FRAME:3", 2, 5), beam("FRAME:3", 5, 6)]
        r = rec.beam_end_offset_weight(nodes, elems)
        self.assertEqual(r["ends_at_column_joint"], 2)

    def test_coordinates_differing_beyond_four_decimals_do_not_match(self):
        nodes = dict(NODES)
        nodes[6] = (6.001, 0.0, 3.0)
        elems = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4), beam("FRAME:3", 2, 5), beam("FRAME:3", 5, 6)]
        r = rec.beam_end_offset_weight(nodes, elems)
        self.assertEqual(r["ends_at_column_joint"], 1)

    def test_section_weight_property_is_the_unit_weight(self):
        elems = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4),
                 dict(beam("FRAME:3", 2, 5), properties={"A": 0.48, "weight": 20.0}),
                 dict(beam("FRAME:3", 5, 4), properties={"A": 0.48, "weight": 20.0})]
        r = rec.beam_end_offset_weight(NODES, elems)
        self.assertAlmostEqual(r["weight_kN"], 2 * 0.48 * 20.0 * 0.5, places=9)  # 9.6, not 12

    def test_zero_section_weight_does_not_fall_back(self):
        elems = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4),
                 dict(beam("FRAME:3", 2, 5), properties={"A": 0.48, "weight": 0}),
                 dict(beam("FRAME:3", 5, 4), properties={"A": 0.48, "weight": 0})]
        r = rec.beam_end_offset_weight(NODES, elems)
        self.assertEqual(r["weight_kN"], 0.0)
        self.assertEqual(r["gamma_kN_m3_used"], [0.0])
        self.assertEqual(r["ends_using_fallback_unit_weight"], 0)

    def test_gamma_values_and_fallback_count_recorded(self):
        r = rec.beam_end_offset_weight(NODES, ELEMS)
        self.assertEqual(r["gamma_kN_m3_used"], [25.0])
        self.assertEqual(r["ends_using_fallback_unit_weight"], 2)
        elems = [col("FRAME:1", 1, 2), col("FRAME:2", 3, 4),
                 dict(beam("FRAME:3", 2, 5), properties={"A": 0.48, "weight": 20.0}),
                 dict(beam("FRAME:3", 5, 4), properties={"A": 0.48, "weight": 20.0})]
        r = rec.beam_end_offset_weight(NODES, elems)
        self.assertEqual(r["gamma_kN_m3_used"], [20.0])
        self.assertEqual(r["ends_using_fallback_unit_weight"], 0)


LEDGER = {"Floor Finish": 18000.0, "Live": 14400.0, "Partition": 18000.0, "Wall": 26100.0, "Self Weight": 209919.758}
ETABS = {"Dead": 263367.314, "Live": 48000.0, "1. DL + LL": 311367.314}


class LedgerTests(unittest.TestCase):
    def test_ratio_gap_and_findings(self):
        r = rec.ledger_vs_etabs(LEDGER, ETABS, offset_weight_kN=8652.444)
        self.assertAlmostEqual(r["opensees_dead_kN"], 272019.758, places=6)
        self.assertAlmostEqual(r["live_ratio"], 0.3, places=9)
        self.assertAlmostEqual(r["dead_gap_kN"], 8652.444, places=6)
        self.assertAlmostEqual(r["gap_explained_fraction"], 1.0, places=6)
        ids = {f["id"] for f in r["findings"]}
        self.assertEqual(ids, {"LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY", "DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS"})

    def test_full_gravity_ledger_has_no_seismic_finding(self):
        ledger = dict(LEDGER, Live=48000.0)
        r = rec.ledger_vs_etabs(ledger, ETABS, offset_weight_kN=1.0)
        self.assertAlmostEqual(r["live_ratio"], 1.0, places=9)
        ids = {f["id"] for f in r["findings"]}
        self.assertNotIn("LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY", ids)
        self.assertNotIn("DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS", ids)

    def test_partial_explanation_is_not_claimed(self):
        r = rec.ledger_vs_etabs(LEDGER, ETABS, offset_weight_kN=4000.0)
        self.assertLess(r["gap_explained_fraction"], 1.0)
        self.assertNotIn("DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS", {f["id"] for f in r["findings"]})

    def test_finding_text_does_not_claim_etabs_behaviour(self):
        r = rec.ledger_vs_etabs(LEDGER, ETABS, offset_weight_kN=8652.444)
        text = next(f["text"] for f in r["findings"] if f["id"] == "DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS")
        self.assertNotIn("ETABS end offsets exclude", text)
        self.assertIn("Self Weight Option is not verified", text)

    def test_zero_or_missing_etabs_live_is_not_computable(self):
        for live in (0.0, None):
            with self.assertRaises(ValueError):
                rec.ledger_vs_etabs(LEDGER, {"Dead": 1.0, "Live": live})
        with self.assertRaises(ValueError):
            rec.reconcile(audit_tables(), {"Dead": 1.0, "Live": 0.0})

    def test_missing_live_case_is_an_error(self):
        with self.assertRaises(ValueError):
            rec.ledger_vs_etabs(LEDGER, {"Dead": 1.0})


def audit_tables():
    return {"nodes": NODES, "solver_elements": ELEMS, "pattern_ledger": LEDGER,
            "scope": {"Assembled solver element count": "4"}, "properties": [], "elements_and_mappings": []}


class ReconcileTests(unittest.TestCase):
    def test_report_labels(self):
        doc = rec.reconcile(audit_tables(), ETABS)
        self.assertEqual(doc["schema"], "ETABS_ASSEMBLY_LEDGER_RECONCILIATION_V1")
        self.assertEqual(doc["status"], "REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE")
        self.assertEqual(doc["engineering_acceptance"], "NOT_VERIFIED")
        self.assertEqual(doc["native_self_weight_option"], "NOT_VERIFIED")
        self.assertAlmostEqual(doc["beam_end_offsets"]["weight_kN"], 12.0, places=9)
        self.assertIn("ledger_vs_etabs", doc)


def write_audit(path):
    wb = openpyxl.Workbook()
    wb.active.title = "Scope"
    wb["Scope"].append(["item", "value"])
    wb["Scope"].append(["Assembled solver element count", "4"])
    ws = wb.create_sheet("Nodes")
    ws.append(["etabs_point_name", "opensees_node_tag", "etabs_storey_number", "coordinates_m", "origin"])
    for tag, xyz in NODES.items():
        ws.append([str(tag), str(tag), "0", json.dumps(list(xyz)), "ETABS source point"])
    ws = wb.create_sheet("Solver elements")
    ws.append(["key", "solver_tag", "node_tags", "category", "properties"])
    for i, e in enumerate(ELEMS):
        ws.append([e["key"], str(100000 + i), json.dumps(e["node_tags"]), e["category"], json.dumps(e["properties"])])
    ws = wb.create_sheet("Elements and mappings")
    ws.append(["key", "property", "category"])
    ws.append(["FRAME:1", "Col", "COLUMN"])
    ws = wb.create_sheet("Pattern ledger")
    ws.append(["pattern", "gravity_kN"])
    for k, v in LEDGER.items():
        ws.append([k, v])
    ws = wb.create_sheet("Properties")
    ws.append(["group", "property", "category", "area_m2", "count"])
    ws.append(["BEAM / B", "B", "BEAM", "0.48", "1"])
    wb.save(path)


def write_reactions(path):
    wb = openpyxl.Workbook()
    wb.active.title = "Program Control"
    ws = wb.create_sheet("Joint Reactions")
    ws.append(["TABLE:  Joint Reactions"])
    ws.append(["Story", "Joint Label", "Unique Name", "Output Case", "Case Type", "Step Type", "FX", "FY", "FZ"])
    ws.append(["", "", "", "", "", "", "kN", "kN", "kN"])
    rows = [("Dead", None, 100.0), ("Dead", None, 163.5), ("Live", None, 48.0),
            ("1. DL + LL", None, 311.5), ("Dead", "Max", 999.0), ("EQX", None, 7.0)]
    for case, step, fz in rows:
        ws.append(["Base", "1", "1", case, "LinStatic", step, 0, 0, fz])
    wb.save(path)


class ReadersAndCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        write_audit(self.dir / "audit.xlsx")
        write_reactions(self.dir / "lot.xlsx")

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_audit_tables_parses_json_cells(self):
        t = rec.read_audit_tables(self.dir / "audit.xlsx")
        self.assertEqual(t["nodes"][2], (0.0, 0.0, 3.0))
        self.assertEqual(t["solver_elements"][2]["node_tags"], [2, 5])
        self.assertEqual(t["solver_elements"][0]["properties"]["A"], 1.0)
        self.assertAlmostEqual(t["pattern_ledger"]["Live"], 14400.0)
        self.assertEqual(t["scope"]["Assembled solver element count"], "4")

    def test_stream_joint_reaction_totals_filters_case_and_step(self):
        totals = cli.stream_joint_reaction_totals(self.dir / "lot.xlsx")
        self.assertAlmostEqual(totals["Dead"], 263.5)
        self.assertAlmostEqual(totals["Live"], 48.0)
        self.assertAlmostEqual(totals["1. DL + LL"], 311.5)
        self.assertNotIn("EQX", totals)

    def test_cli_writes_report_without_paths_or_rows(self):
        out = self.dir / "report.json"
        code = cli.main(["--audit-workbook", str(self.dir / "audit.xlsx"),
                         "--etabs-workbook", str(self.dir / "lot.xlsx"), "--output", str(out)])
        self.assertEqual(code, 0)
        text = out.read_text(encoding="utf-8")
        doc = json.loads(text)
        self.assertEqual(doc["engineering_acceptance"], "NOT_VERIFIED")
        self.assertEqual(doc["ingested_files"]["audit_workbook"]["file_name"], "audit.xlsx")
        self.assertEqual(len(doc["ingested_files"]["etabs_workbook"]["sha256"]), 64)
        self.assertNotIn(str(self.dir), text)
        self.assertAlmostEqual(doc["beam_end_offsets"]["weight_kN"], 12.0, places=9)

    def test_stream_counts_matched_rows_per_case(self):
        _, counts = cli.stream_joint_reaction_totals(self.dir / "lot.xlsx", with_counts=True)
        self.assertEqual((counts["Dead"], counts["Live"], counts["1. DL + LL"]), (2, 1, 1))

    def test_cli_fails_when_live_case_matches_no_rows(self):
        wb = openpyxl.load_workbook(self.dir / "lot.xlsx")
        ws = wb["Joint Reactions"]
        for row in ws.iter_rows(min_row=4):
            if row[3].value == "Live":
                row[3].value = "Other"
        wb.save(self.dir / "nolive.xlsx")
        out = self.dir / "r2.json"
        with self.assertRaises(SystemExit) as ctx:
            cli.main(["--audit-workbook", str(self.dir / "audit.xlsx"),
                      "--etabs-workbook", str(self.dir / "nolive.xlsx"), "--output", str(out)])
        self.assertNotEqual(ctx.exception.code, 0)
        self.assertFalse(out.exists())

    def test_cli_refuses_to_overwrite(self):
        out = self.dir / "report.json"
        out.write_text("keep", encoding="utf-8")
        with self.assertRaises(SystemExit):
            cli.main(["--audit-workbook", str(self.dir / "audit.xlsx"),
                      "--etabs-workbook", str(self.dir / "lot.xlsx"), "--output", str(out)])
        self.assertEqual(out.read_text(encoding="utf-8"), "keep")


@unittest.skipUnless(EVIDENCE.exists(), "V125 reconciliation evidence JSON not generated")
class PinnedV125EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_beam_end_offsets(self):
        b = self.doc["beam_end_offsets"]
        self.assertEqual((b["beam_objects"], b["beam_ends"], b["ends_at_column_joint"]), (750, 1500, 1250))
        self.assertAlmostEqual(b["total_offset_m"], 721.25, places=3)
        self.assertAlmostEqual(b["weight_kN"], 8652.444, places=3)

    def test_ledger_vs_etabs(self):
        r = self.doc["ledger_vs_etabs"]
        self.assertAlmostEqual(r["etabs_totals_kN"]["Dead"], 263367.314, places=3)
        self.assertAlmostEqual(r["etabs_totals_kN"]["Live"], 48000.0, places=3)
        self.assertAlmostEqual(r["live_ratio"], 0.3, places=6)
        self.assertAlmostEqual(r["dead_gap_kN"], 8652.444, places=2)
        self.assertAlmostEqual(r["gap_explained_fraction"], 1.0, places=6)

    def test_labels_and_findings(self):
        self.assertEqual(self.doc["engineering_acceptance"], "NOT_VERIFIED")
        self.assertEqual(self.doc["native_self_weight_option"], "NOT_VERIFIED")
        ids = {f["id"] for f in self.doc["ledger_vs_etabs"]["findings"]}
        self.assertEqual(ids, {"LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY", "DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS"})


if __name__ == "__main__":
    unittest.main()
