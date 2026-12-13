import csv
import json
import pytest
from components.sections import fvd_study as s

STUDY = "engineering/proposals/fvd_optimization_study/FVD_STUDY_STOREY3_FIRST.json"


def test_study_loads_and_order_is_valid():
    study = s.load_study(STUDY)
    assert [r["id"] for r in study["runs"]] == ["R1_TAN_STOREY3", "R2_MALIK_STOREY3_AND_CAP"]


def test_malik_cannot_start_before_tan(tmp_path):
    study = s.load_study(STUDY)
    led = tmp_path / "ledger.json"
    assert s.check_order(study, s.load_ledger(led), "R1_TAN_STOREY3")["ok"]
    with pytest.raises(ValueError, match="not recorded"):
        s.check_order(study, s.load_ledger(led), "R2_MALIK_STOREY3_AND_CAP")
    z = tmp_path / "r1.zip"
    z.write_bytes(b"package")
    s.record_run(led, study, "R1_TAN_STOREY3", z)
    assert s.check_order(study, s.load_ledger(led), "R2_MALIK_STOREY3_AND_CAP")["ok"]
    with pytest.raises(ValueError, match="already recorded"):
        s.record_run(led, study, "R1_TAN_STOREY3", z)
    z.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        s.check_order(study, s.load_ledger(led), "R2_MALIK_STOREY3_AND_CAP")


def test_forward_requirement_rejected(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"runs": [{"id": "B", "requires": ["A"]}, {"id": "A"}]}))
    with pytest.raises(ValueError, match="earlier run"):
        s.load_study(p)


def test_single_lot_gate():
    study = s.load_study(STUDY)
    tan, malik = study["runs"]
    ov = {"assignments": {f"FRAME:{i}": {"target": "FVD_MAXWELL", "citation": "L116 Tan 2014 Cd"} for i in range(20)}}
    assert s.check_single_lot(tan, ov)["devices"] == 20
    with pytest.raises(ValueError, match="not from its lot"):
        s.check_single_lot(malik, ov)
    ov["assignments"]["FRAME:99"] = {"target": "FVD_MAXWELL", "citation": "Malik and Kolay 2023"}
    with pytest.raises(ValueError, match="not from its lot"):
        s.check_single_lot(tan, ov)
    with open("engineering/proposals/fvd_outrigger_malik2023/OpenSees_Element_Overrides_V125_PROPOSED_FVD.json", encoding="utf-8") as f:
        prop = json.load(f)
    assert s.check_single_lot(malik, prop)["devices"] == 16


def test_eta_levels_and_diff(tmp_path):
    elev = {k: 3.8 * k for k in range(1, 26)}
    assert s.eta_levels(elev, 95.0) == list(range(15, 23))
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for p, v in ((a, "2.0"), (b, "3.0")):
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["storey", "peak_drift"])
            w.writerow(["3", v])
    rows = s.diff_tables(a, b, ["storey"])
    assert rows[0]["peak_drift"] == pytest.approx(1.5)
