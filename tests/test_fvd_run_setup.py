import csv
import json
import pytest
from components.sections import fvd_run_setup as m

PROP = "engineering/proposals/fvd_outrigger_malik2023/OpenSees_Element_Overrides_V125_PROPOSED_FVD.json"


def proposal():
    with open(PROP, encoding="utf-8") as f:
        return json.load(f)


def test_velocity_amplitude():
    assert m.damper_velocity_amplitude([0.01, -0.05, 0.02], 0.5) == pytest.approx(0.1)
    with pytest.raises(ValueError):
        m.damper_velocity_amplitude([], 0.5)
    with pytest.raises(ValueError):
        m.damper_velocity_amplitude([0.0, 0.0], 0.5)
    with pytest.raises(ValueError):
        m.damper_velocity_amplitude([1.0], 0.0)


def test_finalize_requires_named_reviewer_and_cd():
    p = proposal()
    with pytest.raises(ValueError):
        m.finalize(p, 2.0e4, " ", "note", "2026-12-10")
    with pytest.raises(ValueError):
        m.finalize(p, 0.0, "A. Engineer", "note", "2026-12-10")
    assert p["active"] is False and p["assignments"]["FRAME:1374"]["parameters"]["Cd"] is None  # input untouched


def test_finalize_passes_activation_gate():
    out = m.finalize(proposal(), 2.1e4, "A. Engineer", "reviewed sizing report", "2026-12-10")
    assert out["active"] is True and len(out["assignments"]) == 16
    sel = out["assignments"]["FRAME:1308"]
    assert sel["parameters"]["Cd"] == 2.1e4 and sel["parameters"]["weight_reviewed"] is True
    assert sel["parameters"]["source_provenance"]["reviewed_by"] == "A. Engineer"


def test_lot_conflict_detects_other_fvd_lot():
    p = proposal()
    assert m.check_lot_conflict(p, {"assignments": {}})["other_device_assignments"] == 0
    other = {"assignments": {"FRAME:9999": {"target": "FVD_MAXWELL", "citation": "L116 Tan 2014"}}}
    with pytest.raises(ValueError, match="other device"):
        m.check_lot_conflict(p, other)
    with pytest.raises(ValueError, match="other device"):  # same frame, different lot
        m.check_lot_conflict(p, {"assignments": {"FRAME:1374": {"target": "FVD_MAXWELL", "citation": "Tan"}}})
    assert m.check_lot_conflict(p, {"assignments": p["assignments"]})["frames"] == 16  # identical copy is fine
    assert m.check_lot_conflict(p, {"assignments": {"FRAME:5": {"target": "BRACE"}}})["other_device_assignments"] == 0


def test_roles_check(tmp_path):
    p = proposal()
    path = tmp_path / "c.csv"
    frames = sorted(k.split(":")[1] for k in p["assignments"])
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_etabs_object", "proposed_role"])
        w.writerows([[o, "CO"] for o in frames])
    assert m.check_roles_in_candidates(p, path)["all_co"] is True
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_etabs_object", "proposed_role"])
        w.writerows([[o, "BT" if o == "1374" else "CO"] for o in frames])
    with pytest.raises(ValueError, match="not CO"):
        m.check_roles_in_candidates(p, path)
