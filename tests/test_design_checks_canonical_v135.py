"""Non-native integration tests for V135 derived outputs and legacy inputs.

[REF docs/source/components/validation/design_checks.py.md]
"""
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.validation.design_checks import (
    design_check_locations, discover_design_drift, run,
)


class DesignChecksCanonicalTests(unittest.TestCase):
    def test_indexed_section_inventory_matches_legacy_order_and_status(self):
        from components.validation.design_checks import _section_inventory, REQUIRED

        data = {
            "frames": [{"object": 1, "category": "BEAM", "properties": {"section": "A"}},
                       {"object": "1", "category": "DUPLICATE", "properties": {"section": "B"}},
                       {"object": 2, "category": "COLUMN"}, {"object": 3}],
            "shells": [{"object": 1, "properties": {"property": "WALL"}},
                       {"object": 1, "properties": {"property": "OTHER"}}],
        }
        criteria = [
            {"member": "FRAME:1", "status": "PASS"},
            {"member": "AREA:1", "status": "FAIL"},
            {"member": "FRAME:1", "status": "FAIL"},
            {"member": "FRAME:1", "status": "FAIL"},
            {"member": "FRAME:2", "status": "PASS"},
            {"status": "CAPACITY REQUIRED"},
            {"member": ["unmatched"], "status": "FAIL"},
            {"member": "AREA:999", "status": "FAIL"},
        ]
        expected = []
        for kind, items in [('FRAME', data['frames']), ('AREA', data['shells'])]:
            for item in items:
                member = kind + ':' + str(item['object'])
                if any(r['member'] == member for r in expected):
                    continue
                found = [r for r in criteria if r.get('member') == member]
                failed = any(r['status'] == 'FAIL' for r in found)
                expected.append(dict(member=member, category=item.get('category',''),
                    section=item.get('properties',{}).get('section',item.get('properties',{}).get('property','')),
                    status='FAIL' if failed else 'NOT EVALUATED',
                    checks_supplied=len(found), required_checks=', '.join(REQUIRED),
                    reason='A supplied criterion fails' if failed else
                    'Whole-section design requires all governing combinations, stations, interactions, stability and detailing evidence; individual checks listed separately.'))
        actual = _section_inventory(data, criteria)
        self.assertEqual(actual, expected)
        self.assertEqual([r['member'] for r in actual],
                         ['FRAME:1','FRAME:2','FRAME:3','AREA:1'])
        self.assertEqual([r['checks_supplied'] for r in actual], [3,1,0,1])
        self.assertEqual([r['status'] for r in actual],
                         ['FAIL','NOT EVALUATED','NOT EVALUATED','FAIL'])
        self.assertEqual(_section_inventory({}, criteria), [])

    def test_indexed_inventory_retains_first_failure_short_circuit(self):
        from components.validation.design_checks import _section_inventory

        data = {'frames': [{'object': 1}]}
        self.assertEqual(_section_inventory(data, [
            {'member': 'FRAME:1', 'status': 'FAIL'}, {'member': 'FRAME:1'}
        ])[0]['checks_supplied'], 2)
        with self.assertRaises(KeyError):
            _section_inventory(data, [
                {'member': 'FRAME:1'}, {'member': 'FRAME:1', 'status': 'FAIL'}
            ])

    def test_combined_actions_preserve_order_and_original_component_sums(self):
        from components.validation.design_checks import combine_actions, COMPONENTS
        digest = 'a' * 64
        vectors = {'DL': [1e16, -1e16, 1., -0., 1e-12, 3.],
                   'LL': [1., -1., 3., -0., 2e-12, -4.],
                   'EX': [-1e16, 1e16, -2., 0., -3e-12, 7.]}
        rows = [dict(limit_state=state, member=member, station='end',
                     axes='local', basis_case=basis, model_sha256=digest,
                     response_kind='signed_first_order_linear_increment',
                     **dict(zip(COMPONENTS, values)))
                for state in ('ULS','SLS') for member in ('FRAME:2','FRAME:1')
                for basis, values in vectors.items()
                if not (member == 'FRAME:2' and basis == 'EX')]
        cases = [{'case': 'U', 'limit_state': 'ULS',
                  'factors': {'DL': 1., 'LL': 1., 'EX': 1.}},
                 {'case': 'S', 'limit_state': 'SLS',
                  'factors': {'EX': -.3, 'DL': 1.2, 'LL': .6}}]
        result, issues = combine_actions(rows, cases, digest)
        self.assertEqual([(r['case'], r['member']) for r in result],
                         [('U','FRAME:1'),('S','FRAME:1')])
        for row, case in zip(result, cases):
            self.assertEqual([row[c] for c in COMPONENTS],
                [sum(f * vectors[b][i] for b, f in case['factors'].items())
                 for i in range(6)])
        self.assertEqual([(r['case'],r['member'],r['reason']) for r in issues],
                         [('U','FRAME:2','Missing basis: EX'),
                          ('S','FRAME:2','Missing basis: EX')])
        with self.assertRaisesRegex(ValueError, 'Duplicate action basis'):
            combine_actions(rows+[rows[0]], cases, digest)

    def test_combination_coverage_counts_preserve_order_and_partial_status(self):
        from components.validation.design_checks import _combination_coverage

        cases = [
            dict(case=name, limit_state=state, factors={'DL': 1., 'LL': .3},
                 clause='fixture', note='fixture')
            for name, state in [('B', 'SLS'), ('A', 'ULS'), ('C', 'ULS'), ('A', 'ULS')]
        ]
        combined = [{'case': name, 'member': 'FRAME:1'}
                    for name in ('A', 'B', 'A', 'unlisted', 'A')]
        expected = []
        for c in cases:
            n = sum(r['case'] == c['case'] for r in combined)
            expected.append(dict(case=c['case'], limit_state=c['limit_state'],
                expression=' + '.join(f'{f:g} {b}' for b, f in c['factors'].items()),
                clause=c['clause'], action_rows=n,
                status='PARTIAL FIRST ORDER ACTIONS' if n else 'NOT EVALUATED',
                note=c['note']))
        self.assertEqual(_combination_coverage(cases, combined), expected)
        self.assertEqual([r['action_rows'] for r in expected], [1, 3, 0, 3])
        self.assertEqual(_combination_coverage([], combined), [])
        self.assertTrue(all(r['status'] == 'NOT EVALUATED'
                            for r in _combination_coverage(cases, [])))

    def test_gravity_level_index_preserves_overlap_and_source_ties(self):
        from components.validation.response_inventory import (
            _gravity_level_criticals, _legacy_gravity_level_criticals,
        )
        import random

        rng = random.Random(7821)
        for _ in range(250):
            nodes = [
                dict(tag=j, z_m=rng.choice([0., -0., 3.8, 3.8000003,
                     3.8000099, 3.80001, 3.8000101, 7.6]),
                     uz_m=rng.choice([-1., -0., 0., .1]))
                for j in range(rng.randrange(0, 100))
            ]
            expected = list(_legacy_gravity_level_criticals(nodes))
            actual = list(_gravity_level_criticals(nodes))
            self.assertEqual(len(actual), len(expected))
            self.assertTrue(all(a is b for a, b in zip(actual, expected)))

    def test_gravity_level_index_keeps_incremental_legacy_failure(self):
        from components.validation.response_inventory import _gravity_level_criticals

        first = {'tag': 1, 'z_m': 0., 'uz_m': -.01}
        nodes = [first, {'tag': 2, 'z_m': 3.8}]
        selected = _gravity_level_criticals(nodes)
        self.assertIs(next(selected), first)
        with self.assertRaises(KeyError):
            next(selected)
        self.assertEqual(list(_gravity_level_criticals([])), [])

    def test_new_and_legacy_drift_are_discovered_once(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            drift=base/"03_ESM"/"RUNS"/"ULS"/"X"
            drift.mkdir(parents=True)
            filename=drift/"Drift_Check_ULS_X.csv"
            with filename.open("w",newline="",encoding="utf-8") as stream:
                w=csv.DictWriter(stream,fieldnames=[
                    "limit_state","design_drift_ratio","story_number","axis"
                ])
                w.writeheader()
                w.writerow(dict(limit_state="ULS",design_drift_ratio="0.005",
                                story_number=1,axis="X"))
            review=base/"03_ESM"/"REVIEW_SNAPSHOTS"/"copy"
            review.mkdir(parents=True)
            (review/filename.name).write_bytes(filename.read_bytes())
            rows,issues=discover_design_drift(base)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["status"],"PASS")
            self.assertEqual(rows[0]["limit_state"],"ULS")

    def test_legacy_criteria_read_without_overwriting_and_canonical_report(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            source=base/"OpenSees_Complete_Model_Data_V118.json"
            source.write_text(json.dumps({"frames":[],"shells":[]}),encoding="utf-8")
            modelhash=hashlib.sha256(source.read_bytes()).hexdigest()
            new,old=design_check_locations(base)
            old.mkdir(parents=True)
            legacy=old/"Section_Criteria_V135.csv"
            with legacy.open("w",newline="",encoding="utf-8") as stream:
                writer=csv.DictWriter(stream,fieldnames=[
                    "limit_state","case","member","check","demand","limit",
                    "unit","concurrent_action_id","model_sha256","reviewed",
                    "source","clause","result_file"])
                writer.writeheader()
                writer.writerow(dict(limit_state="ULS",case="TEST",member="FRAME:1",
                    check="shear",demand="10",limit="20",unit="kN",
                    concurrent_action_id="source:1",model_sha256=modelhash,
                    reviewed="true",source="reviewed synthetic test",clause="TEST",
                    result_file=str(source)))
            legacy_sha=hashlib.sha256(legacy.read_bytes()).hexdigest()
            with patch("components.validation.settings_audit.audit",
                       return_value={"rows":[]}):
                report,out=run(base)
            self.assertEqual(out,new)
            self.assertEqual(report["tables"]["Section checks"][0]["status"],"PASS")
            self.assertEqual(report["overall"],"INCOMPLETE")
            self.assertEqual(report["input_criteria_sources"]["Section_Criteria_V135.csv"],
                             str(legacy.resolve()))
            self.assertEqual(hashlib.sha256(legacy.read_bytes()).hexdigest(),legacy_sha)
            self.assertTrue((new/"Design_Check_Report_V135.xlsx").exists())
            self.assertFalse((old/"Design_Check_Report_V135.xlsx").exists())
            new_criteria=new/"Section_Criteria_V135.csv"
            with new_criteria.open("a",encoding="utf-8",newline="") as stream:
                stream.write("SLS,EDITED,FRAME:2,shear,11,20,kN,source:2,"+
                             modelhash+",true,reviewed synthetic test,TEST,"+
                             str(source)+"\n")
            with patch("components.validation.settings_audit.audit",
                       return_value={"rows":[]}):
                report2,out2=run(base)
            self.assertEqual(out2,new)
            self.assertEqual(report2["input_criteria_sources"]["Section_Criteria_V135.csv"],
                             str(new_criteria.resolve()))
            self.assertEqual(hashlib.sha256(legacy.read_bytes()).hexdigest(),legacy_sha)


if __name__=="__main__":
    unittest.main()
