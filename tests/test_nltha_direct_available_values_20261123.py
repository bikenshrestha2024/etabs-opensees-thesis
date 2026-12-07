"""Reuse available project/source inputs without granting nonlinear readiness approval."""
import hashlib
import csv
import json
from pathlib import Path

import pytest

from components.model.readiness import bind_readiness_draft, READINESS_CHECK_KEYS
from components.model.readiness_available_values import (
    collect_available_project_values, attach_available_values_to_draft)

ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=ROOT/"OpenSees_Model_Readiness_Template_V116.json"


def project(root):
    model=root/"OpenSees_Complete_Nonlinear_Model.py"
    model.write_text("# existing nonlinear builder",encoding="utf-8")
    cfg=root/"OpenSees_Complete_Model_Config_V118.json"
    cfg.write_text(json.dumps({
        "gravity_factors":{"Dead":1.0,"Live":0.3},
        "mass_factors":{"Dead":1.0,"Live":0.3},
        "slab_bending_factor":0.25,
        "slab_bending_factor_sls":0.35,
        "nonlinear_materials_file":"",
        "nonlinear_wall_fsam_tags":{},
        "nonlinear_parameters_reviewed":False}),encoding="utf-8")
    data=root/"OpenSees_Complete_Model_Data_V118.json"
    data.write_text(json.dumps({
        "nodes":{"1":[0,0,0],"2":[0,0,3]},
        "shells":[{"category":"SHEAR WALL","properties":{"property":"W600","thickness":0.6}},
                  {"category":"FLOOR","properties":{"property":"S150","thickness":0.15}}],
        "diaphragms":[{"id":"D1"}],
        "gravity_by_pattern_kN":{"Dead":1200,"Live":100},
    }),encoding="utf-8")
    modal=root/"04_MODAL"/"RUNS"/"ULS"/"model_case"/"run"/"02_RESULTS"/"NBC105_Modal_V111.json"
    modal.parent.mkdir(parents=True)
    modal.write_text(json.dumps({
        "model_sha256":hashlib.sha256(data.read_bytes()).hexdigest(),
        "limit_state":"ULS",
        "rows":[{"mode":1,"period_s":2.4,
                 "UX_cumulative_percent":80,"UY_cumulative_percent":70},
                {"mode":2,"period_s":1.7,
                 "UX_cumulative_percent":91.7,"UY_cumulative_percent":91.3}],
        "engineering_acceptance":"NOT_VERIFIED",
    }),encoding="utf-8")
    return model,modal


def test_direct_values_read_exact_project_files_and_published_literature(tmp_path):
    model,modal=project(tmp_path)
    result=collect_available_project_values(model)
    assert result["approval_status"]=="UNAPPROVED"
    assert result["model"]["sha256"]==hashlib.sha256(model.read_bytes()).hexdigest()
    values=result["available_values"]
    assert values["source_config"]["slab_bending_factor"]==0.25
    assert values["source_config"]["gravity_factors"]["Live"]==0.3
    assert values["geometry"]["wall_properties_m"]["W600"]==0.6
    assert values["geometry"]["shell_count"]==2
    assert values["literature_research_only"]["web_fsam"]["rho_x"]==0.0074
    assert values["literature_research_only"]["web_fsam"]["rho_y"]==0.0074
    assert values["literature_research_only"]["boundary_fsam"]["rho_y"]==0.0587
    assert values["literature_research_only"]["source_scope"]=="SPECIMEN_ONLY_NOT_PROJECT_VERIFIED"
    assert len(result["checklist_candidates"])==len(READINESS_CHECK_KEYS)
    assert result["checklist_candidates"]["modal_periods_modes_and_mass_participation_reviewed"]["status"]=="SOURCE_FOUND_REVIEW_REQUIRED"
    assert result["modal_reference"]["status"]=="MATCHED_SERIALIZED_MODEL_REVIEW_REQUIRED"
    assert all(not x.get("approved",False) for x in result["checklist_candidates"].values())
    assert all(str(tmp_path) in x["path"] for x in result["source_files"].values())
    assert modal.is_file()


def test_mismatched_modal_results_not_used_as_model_proof(tmp_path):
    model,modal=project(tmp_path)
    obj=json.loads(modal.read_text())
    obj["model_sha256"]="0"*64
    modal.write_text(json.dumps(obj))
    result=collect_available_project_values(model)
    assert result["modal_reference"]["status"]=="MODEL_SHA_MISMATCH_NOT_REUSED"
    assert "modal_mass_screen" not in result["available_values"]


def test_compact_modal_run_is_discovered(tmp_path):
    model, legacy = project(tmp_path)
    compact = tmp_path / "04_MODAL" / "RUNS" / "ULS" / "run" / "02_RESULTS" / legacy.name
    compact.parent.mkdir(parents=True)
    legacy.rename(compact)
    result = collect_available_project_values(model)
    assert result["modal_reference"]["status"] == "MATCHED_SERIALIZED_MODEL_REVIEW_REQUIRED"
    assert result["source_files"]["MATCHED_MODAL_ULS"]["path"] == str(compact)


def test_literature_status_is_read_from_project_manifest_as_bibliography(tmp_path):
    from openpyxl import Workbook
    from components.model.readiness_available_values import LITERATURE_STATUS_INPUT

    model, _ = project(tmp_path)
    workbook = tmp_path / LITERATURE_STATUS_INPUT
    workbook.parent.mkdir()
    with (ROOT / 'LITERATURE' / 'MASTER_LITERATURE_INDEX.csv').open(encoding='utf-8-sig', newline='') as index:
        citation = next(csv.DictReader(index))
    book = Workbook()
    book.active.title = 'Status'
    book.active.append(('ID', 'Title', 'DOI', 'Read status'))
    book.active.append((citation['ID'], citation['Title'], citation['DOI'], 'READ_IN_FULL'))
    book.save(workbook)

    snapshot = collect_available_project_values(model)
    status = snapshot['available_values']['literature_reading_status']
    assert status['reading_status_by_index_id'] == {citation['ID']: 'READ_IN_FULL'}
    assert status['scope'] == 'BIBLIOGRAPHIC_STATUS_ONLY'
    assert snapshot['source_files']['LITERATURE_STATUS_WORKBOOK']['sha256'] == hashlib.sha256(workbook.read_bytes()).hexdigest()
    assert 'nonlinear_materials_file' in snapshot['missing_production_inputs']
    assert snapshot['approval_status'] == 'UNAPPROVED'

    book.active['C2'] = '10.0000/different-paper'
    book.save(workbook)
    values = collect_available_project_values(model)['available_values']
    assert 'mismatched citation' in values['literature_status_issue']
    assert 'literature_reading_status' not in values


def test_native_etabs_input_audit_requires_selected_source_identity(tmp_path):
    from components.model.readiness_available_values import NATIVE_SECTION_AUDIT

    model, _ = project(tmp_path)
    context = tmp_path / '00_SOURCE_MANIFEST' / 'PROJECT_CONTEXT.json'
    context.parent.mkdir()
    context.write_text(json.dumps({'source_edb_sha256': '1' * 64}), encoding='utf-8')
    path = tmp_path / NATIVE_SECTION_AUDIT
    path.parent.mkdir(parents=True)
    audit = {'schema': 'ETABS_NATIVE_NLTHA_INPUT_AUDIT_V1', 'source_edb_sha256': '2' * 64,
             'assembled_model_sha256': hashlib.sha256((tmp_path / 'OpenSees_Complete_Model_Data_V118.json').read_bytes()).hexdigest(),
             'source_unchanged': True, 'wall_sections': {'Wall 600': {'thickness_mm': 600}}}
    path.write_text(json.dumps(audit), encoding='utf-8')
    stale = collect_available_project_values(model)['available_values']
    assert 'etabs_native_section_inputs' not in stale
    assert 'does not match' in stale['etabs_native_section_inputs_issue']

    audit['source_edb_sha256'] = '1' * 64
    path.write_text(json.dumps(audit), encoding='utf-8')
    snapshot = collect_available_project_values(model)
    assert snapshot['available_values']['etabs_native_section_inputs']['wall_sections']['Wall 600']['thickness_mm'] == 600
    assert snapshot['approved_for_nltha'] is False

    audit['assembled_model_sha256'] = '3' * 64
    path.write_text(json.dumps(audit), encoding='utf-8')
    assert 'assembled model SHA-256' in collect_available_project_values(model)['available_values']['etabs_native_section_inputs_issue']


def test_attach_preserves_review_edited_during_discovery(tmp_path, monkeypatch):
    from components.model import readiness_available_values as owner

    model, _ = project(tmp_path)
    draft = bind_readiness_draft(TEMPLATE, model)

    def concurrent_review(*_args, **_kwargs):
        updated = json.loads(draft.read_text(encoding="utf-8"))
        updated["approved_for_nltha"] = True
        draft.write_text(json.dumps(updated), encoding="utf-8")
        return {}

    monkeypatch.setattr(owner, "collect_available_project_values", concurrent_review)
    with pytest.raises(RuntimeError, match="changed during value collection"):
        attach_available_values_to_draft(model, draft)
    assert json.loads(draft.read_text(encoding="utf-8"))["approved_for_nltha"] is True


def test_attach_snapshot_to_bound_unapproved_draft_without_approving(tmp_path):
    model,_=project(tmp_path)
    draft=bind_readiness_draft(TEMPLATE,model)
    obj=json.loads(draft.read_text())
    obj["evidence"]["etabs_topology_and_story_mapping_reviewed"]="Human note - retained"
    draft.write_text(json.dumps(obj))
    config=(tmp_path/"OpenSees_Complete_Model_Config_V118.json").read_bytes()
    out=attach_available_values_to_draft(model,draft)
    after=json.loads(draft.read_text())
    assert out==draft
    assert after["approved_for_nltha"] is False
    assert all(after["checks"][x] is False for x in READINESS_CHECK_KEYS)
    assert after["evidence"]["etabs_topology_and_story_mapping_reviewed"]=="Human note - retained"
    assert after["available_project_values"]["available_values"]["geometry"]["wall_properties_m"]["W600"]==0.6
    assert (tmp_path/"OpenSees_Complete_Model_Config_V118.json").read_bytes()==config


def test_refuse_promoting_or_rewriting_approved_or_wrong_model_draft(tmp_path):
    model,_=project(tmp_path)
    draft=bind_readiness_draft(TEMPLATE,model)
    original=json.loads(draft.read_text())
    original["approved_for_nltha"]=True
    draft.write_text(json.dumps(original))
    old=draft.read_bytes()
    with pytest.raises(ValueError,match="approved"):
        attach_available_values_to_draft(model,draft)
    assert draft.read_bytes()==old
    original["approved_for_nltha"]=False
    original["model_script_sha256"]="bad"
    draft.write_text(json.dumps(original))
    old=draft.read_bytes()
    with pytest.raises(ValueError,match="binding"):
        attach_available_values_to_draft(model,draft)
    assert draft.read_bytes()==old


def test_missing_material_mapping_kept_unresolved_not_backfilled_from_peer(tmp_path):
    model,_=project(tmp_path)
    result=collect_available_project_values(model)
    missing=result["missing_production_inputs"]
    assert {"nonlinear_materials_file","nonlinear_wall_fsam_tags",
            "nonlinear_parameters_reviewed"} <= set(missing)
    assert result["available_values"]["literature_research_only"]["web_fsam"]["rho_x"]==0.0074


def test_ulssls_modal_results_loaded_separately_for_same_model(tmp_path):
    model,uls=project(tmp_path)
    sls=tmp_path/"04_MODAL"/"RUNS"/"SLS"/"case"/"run"/"02_RESULTS"/"NBC105_Modal_V111.json"
    sls.parent.mkdir(parents=True)
    payload=json.loads(uls.read_text())
    payload["limit_state"]="SLS"
    payload["rows"][0]["period_s"]=2.8
    sls.write_text(json.dumps(payload))
    result=collect_available_project_values(model)
    screens=result["available_values"]["modal_mass_screen_by_state"]
    assert set(screens)=={"ULS","SLS"}
    assert screens["ULS"]["limit_state"]=="ULS"
    assert screens["SLS"]["limit_state"]=="SLS"
    assert screens["ULS"]["periods_first_three_s"][0]==2.4
    assert screens["SLS"]["periods_first_three_s"][0]==2.8
    assert result["modal_reference"]["status"]=="MATCHED_SERIALIZED_MODEL_REVIEW_REQUIRED"


def test_modal_ambiguous_same_state_does_not_use_that_state(tmp_path):
    model,uls=project(tmp_path)
    other=tmp_path/"04_MODAL"/"RUNS"/"ULS"/"new_case"/"run"/"02_RESULTS"/"NBC105_Modal_V111.json"
    other.parent.mkdir(parents=True)
    other.write_bytes(uls.read_bytes())
    result=collect_available_project_values(model)
    assert result["modal_reference"]["status"]=="AMBIGUOUS_MATCHED_MODAL_SOURCES_NOT_REUSED"
    assert "modal_mass_screen" not in result["available_values"]
    assert "modal_mass_screen_by_state" not in result["available_values"]


def test_material_digest_is_read_once_per_snapshot_and_recomputed_on_refresh(tmp_path, monkeypatch):
    from components.model import readiness_available_values as owner

    model, _ = project(tmp_path)
    material = tmp_path / "materials.py"
    cfg = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    config = json.loads(cfg.read_text(encoding="utf-8"))
    config["nonlinear_materials_file"] = material.name
    cfg.write_text(json.dumps(config), encoding="utf-8")
    original_hash = owner._sha256
    calls = []

    def count_material_hash(path):
        if Path(path) == material:
            calls.append(path)
        return original_hash(path)

    monkeypatch.setattr(owner, "_sha256", count_material_hash)
    for index, payload in enumerate((b"# synthetic material A", b"# synthetic material B"), 1):
        material.write_bytes(payload)
        snapshot = owner.collect_available_project_values(model)
        expected = hashlib.sha256(payload).hexdigest()
        assert snapshot["source_files"]["PROJECT_NONLINEAR_MATERIAL_FILE"]["sha256"] == expected
        assert snapshot["available_values"]["selected_material_file"]["source_sha256"] == expected
        assert len(calls) == index
        assert snapshot["approved_for_nltha"] is False


def test_all_modal_candidates_are_examined_beyond_old_caps(tmp_path):
    model, first = project(tmp_path)
    payload = json.loads(first.read_text())
    for i in range(45):
        candidate = tmp_path / "04_MODAL" / "RUNS" / "ULS" / f"a{i:03}" / "run" / "02_RESULTS" / first.name
        candidate.parent.mkdir(parents=True)
        candidate.write_text(json.dumps(dict(payload, model_sha256="0" * 64)))
    result = collect_available_project_values(model)
    assert result["modal_reference"]["candidate_count"] == 46
    assert result["modal_reference"]["matched_state_count"] == 1
    duplicate = tmp_path / "04_MODAL" / "RUNS" / "ULS" / "zzzz" / "run" / "02_RESULTS" / first.name
    duplicate.parent.mkdir(parents=True)
    duplicate.write_bytes(first.read_bytes())
    result = collect_available_project_values(model)
    assert result["modal_reference"]["candidate_count"] == 47
    assert result["modal_reference"]["status"] == "AMBIGUOUS_MATCHED_MODAL_SOURCES_NOT_REUSED"
    assert "modal_mass_screen" not in result["available_values"]
    from components.model.readiness_gui import available_evidence
    _, found = available_evidence(model, with_metadata=True)
    assert str(duplicate) in found["modal_periods_modes_and_mass_participation_reviewed"]


def test_unreadable_modal_candidate_does_not_prove_unique_match(tmp_path):
    model, first = project(tmp_path)
    broken = tmp_path / "04_MODAL" / "RUNS" / "ULS" / "broken" / "run" / "02_RESULTS" / first.name
    broken.parent.mkdir(parents=True)
    broken.write_text("{invalid")
    result = collect_available_project_values(model)
    assert result["modal_reference"]["status"] == "MODAL_SCAN_INCOMPLETE_NOT_REUSED"
    assert result["modal_reference"]["rejected_candidate_count"] == 1
    assert result["modal_reference"]["incomplete_states"] == ["ULS"]
    assert "modal_mass_screen" not in result["available_values"]
