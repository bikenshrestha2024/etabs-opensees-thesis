"""Status chips of the readiness window: counts and states from real inputs only."""
import unittest
import json

from components.model.readiness import READINESS_CHECK_KEYS
from components.model.readiness_gui import readiness_status_summary


def test_config_refresh_updates_both_chips_and_prerequisite_notice(tmp_path):
    from components.model.readiness_gui import current_readiness_display

    model = tmp_path / 'OpenSees_Complete_Nonlinear_Model.py'
    draft = tmp_path / 'readiness.json'
    model.write_text('# synthetic builder', encoding='utf-8')
    config, notice = current_readiness_display(model, draft)
    assert states(readiness_status_summary({}, {}, config, False))['Material file'] == 'bad'
    assert '[material_file_missing]' in notice

    (tmp_path / 'materials.py').write_text('# defined research materials', encoding='utf-8')
    config_path = tmp_path / 'OpenSees_Complete_Model_Config_V118.json'
    config_path.write_text(json.dumps({
        'nonlinear_materials_file': 'materials.py',
        'nonlinear_wall_fsam_tags': {'Wall': 100},
        'nonlinear_parameters_reviewed': True,
        'nonlinear_parameters_review_basis': {'status': 'USER_DECLARED'},
    }), encoding='utf-8')
    config, notice = current_readiness_display(model, draft)
    chips = states(readiness_status_summary({}, {}, config, False))
    assert chips['Material file'] == 'ok'
    assert chips['Parameter review'] == 'warn'
    assert '[material_file_missing]' not in notice
    assert '[project_material_calibration]' in notice
    from components.model.readiness import approval_binding_problems, diagnose_nonlinear_readiness, gate_binding_blockers

    assert any('trial material transfer' in item for item in approval_binding_problems(model))
    diagnosis = diagnose_nonlinear_readiness({'model_script': str(model), 'model_readiness_json': str(draft)})
    assert {issue['code'] for issue in gate_binding_blockers(diagnosis, {'approved_for_nltha': True})} == {'project_material_calibration'}


def states(summary):
    return {label: state for label, _text, state in summary}


class SummaryTests(unittest.TestCase):
    def test_empty_draft_is_all_open(self):
        s = states(readiness_status_summary({}, {}, {}, False))
        self.assertEqual(s["Checks confirmed"], "bad")
        self.assertEqual(s["Material file"], "bad")
        self.assertEqual(s["Wall FSAM tags"], "bad")
        self.assertEqual(s["Parameter review"], "bad")
        self.assertEqual(s["Approval"], "warn")

    def test_counts_use_all_sixteen_keys(self):
        checks = {k: i < 4 for i, k in enumerate(READINESS_CHECK_KEYS)}
        out = {l: t for l, t, _ in readiness_status_summary(checks, {}, {}, False)}
        self.assertEqual(out["Checks confirmed"], "4 / 16")

    def test_placeholder_evidence_does_not_count(self):
        evidence = {READINESS_CHECK_KEYS[0]: "AVAILABLE FOR REVIEW: x",
                    READINESS_CHECK_KEYS[1]: "PEER 2015/12 App B.3 research transfer"}
        out = {l: t for l, t, _ in readiness_status_summary({}, evidence, {}, False)}
        self.assertEqual(out["Evidence references"], "1 / 16")

    def test_configured_material_and_declared_trial_review(self):
        cfg = {"nonlinear_materials_file": "Research_Wall_Materials.py",
               "nonlinear_wall_fsam_tags": {"Wall 600": 962000},
               "nonlinear_parameters_reviewed": True,
               "nonlinear_parameters_review_basis": {"status": "USER_DECLARED"}}
        full = readiness_status_summary({k: True for k in READINESS_CHECK_KEYS},
                                        {k: "ref" for k in READINESS_CHECK_KEYS}, cfg, True)
        s, t = states(full), {l: x for l, x, _ in full}
        self.assertEqual(s["Checks confirmed"], "ok")
        self.assertEqual(s["Material file"], "ok")
        self.assertEqual(t["Wall FSAM tags"], "1")
        self.assertEqual(s["Parameter review"], "warn")   # declared trial, not calibration
        self.assertIn("trial", t["Parameter review"].lower())
        self.assertEqual(s["Approval"], "bad")
        self.assertIn("blocked", t["Approval"])

    def test_reviewed_without_declaration_basis_is_ok(self):
        cfg = {"nonlinear_parameters_reviewed": True}
        self.assertEqual(states(readiness_status_summary({}, {}, cfg, False))["Parameter review"], "ok")


if __name__ == "__main__":
    unittest.main()
