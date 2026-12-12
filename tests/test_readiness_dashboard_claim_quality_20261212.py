import json
from components.model.readiness_dashboard import audit
from components.model.readiness_gui import prepare


def _signed_folder(tmp_path, reference, reviewer):
    model = tmp_path / "OpenSees_Complete_Nonlinear_Model.py"
    model.write_text("# placeholder builder\n", encoding="utf-8")
    draft = prepare(model)
    data = json.loads(draft.read_text(encoding="utf-8-sig"))
    for k in data["checks"]:
        data["checks"][k] = True
        data["evidence"][k] = reference
    data["review_metadata"] = {k: {"reviewer": reviewer, "reviewed_on": "2026-12-12"} for k in data["checks"]}
    draft.write_text(json.dumps(data), encoding="utf-8")
    return model


def test_placeholder_claims_are_not_reported_as_reviewed(tmp_path):
    model = _signed_folder(tmp_path, "a", "a")
    r = audit(tmp_path, model)
    assert r["counts"]["REVIEWED_SIGNOFF_CLAIM"] == 0
    assert r["counts"]["SIGNOFF_CLAIM_PLACEHOLDER_ENTRY"] == len(r["groups"])


def test_claim_without_files_is_flagged(tmp_path):
    model = _signed_folder(tmp_path, "Drawing S-101 rev B", "Reviewer X")
    r = audit(tmp_path, model)
    assert r["counts"]["REVIEWED_SIGNOFF_CLAIM"] == 0
    assert r["counts"]["SIGNOFF_CLAIM_WITHOUT_EVIDENCE"] == len(r["groups"])
