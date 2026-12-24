"""Component actions, separate partial histories and method-specific demand."""
import json

import pytest

from components.model import core_review, recorder_audit as audit


def test_action_ranges_preserve_signs_and_separate_modal_cases():
    import numpy as np
    book = audit.ActionRanges()
    keys = [("9", "100001", "BEAM", "B", "1", "I+")]
    book.add("ULS", "MRSM", "MRSM_POS", audit.FRAME, np.array([[4, 5, 2, -8, -1, 6.]]))
    book.add("ULS", "MRSM", "MRSM_NEG", audit.FRAME, np.array([[-7, 1, -3, 2, -5, 6.]]))
    book.add("SLS", "ESM", "ESM_SLS", audit.FRAME, np.full((1, 6), 20.))
    rows = list(book.rows(audit.FRAME, keys))
    assert len(rows) == 2
    assert rows[0]["P_kN_min"] == -7 and rows[0]["P_kN_max_case"] == "MRSM_POS"
    assert rows[0]["T_kNm_min"] == -8 and rows[0]["T_kNm_max_case"] == "MRSM_NEG"
    assert rows[0]["Mz_kNm_max_case"] == "MRSM_POS"
    assert rows[1]["state"] == "SLS" and rows[1]["Vy_kN_min"] == 20


def test_host_map_checks_two_legs_and_both_sides_of_apex():
    legs = [dict(source_frame=str(i), node_i=i, node_j=3, bay="A", storey=13, axis="X") for i in (1, 2)]
    frame = lambda name, a, b: dict(object=name, nodes=[a, b], category="BEAM")
    frames = [frame("9", 1, 3), frame("9", 3, 2)]
    cuts = [("9", str(tag), "BEAM", "B", "1", cut) for tag in (100001, 100002) for cut in ("I+", "J-")]
    pins = audit.pin_cuts(frames, legs, cuts)
    assert len(pins) == 4
    assert pins[1]["node"] == pins[2]["node"] == 3
    assert pins[1]["hosts"] == "1 / 2"
    with pytest.raises(ValueError, match="apex"):
        audit.pin_cuts(frames, legs[:1], cuts)
    with pytest.raises(ValueError, match="apex"):
        audit.pin_cuts(frames, legs, cuts[:2])


def test_six_actions_fail_closed_on_wrong_scope_and_nan(tmp_path):
    file = tmp_path / "frame.csv"
    header = "combination,object,tag,category,section,station_m,cut,scope," + ",".join(audit.FRAME) + "\n"
    row = "ESM_1,2,15,BEAM,B,0,I+,CONCURRENT_SIGNED_STATIC_ACTIONS,-1,2,3,-4,5,6\n"
    file.write_text(header + row)
    keys, block = audit._block(file, "ESM_1", audit.FRAME, None)
    assert block.tolist() == [[-1, 2, 3, -4, 5, 6]]
    for bad in (row.replace("-4", "NaN"), row.replace("ESM_1", "MRSM"), row.replace("I+", "J-")):
        file.write_text(header + bad)
        with pytest.raises(ValueError):
            audit._block(file, "ESM_1", audit.FRAME, keys)


def test_closed_short_history_retains_sign_and_device_axis(tmp_path):
    (tmp_path / "Transient_Performance.json").write_text(json.dumps(dict(physical_time_s=2, target_time_s=40)))
    (tmp_path / "Full_Recorder_Index.json").write_text(json.dumps(dict(status="COMPLETE", through_s=1,
        native=[], unread_elements=[])))
    (tmp_path / "Device_Accepted_Step_History.csv").write_text(
        "time_s,element_tag,device_kind,relative_displacement_m,relative_velocity_m_s,signed_force_kN\n"
        "0.5,20,FVD,1,2,-3\n1.0,20,FVD,0,1,2\n2,20,FVD,2,3,4\n")
    info, rows = audit.snapshot(tmp_path, "A")
    assert info["scope"] == "Partial" and info["through_s"] == 1.
    assert len(rows) == 3 and rows[-1]["signed"] == -3. and rows[-1]["time_s"] == .5


def test_sls_comparison_retains_tension_reference_and_requires_unique_cases(monkeypatch):
    cases = [dict(state="ULS", case="ULS_GRAVITY", file="r")]
    for s in ("ULS", "SLS"):
        for m in ("ESM", "MRSM"):
            cases.extend(dict(state=s, case=f"{m}_{s}_{i}", file="r") for i in range(16 if s == "ULS" else 8))
    members = [dict(kind=k, member=k, shear_ceiling_kN=100) for k in ("PIER", "COUPLING_BEAM")]
    monkeypatch.setattr(core_review, "envelopes", lambda n, group: [
        dict(r, V_kN=125, face="A", case=group[0]["case"], shear_ceiling_kN=200) for r in members])
    rows = list(core_review.by_method("M1", cases, members))
    assert len(rows) == 10 and rows[-1]["peak_ratio"] == 1.25 and rows[-1]["scope"] == "Diagnostic only"
    cases[-1] = cases[-2]
    with pytest.raises(ValueError):
        list(core_review.by_method("M1", cases, members))


def test_legacy_header_does_not_count_as_complete(tmp_path):
    file = tmp_path / "beam.csv"
    file.write_text("object,V_mid_kN\n462,0\n")
    with pytest.raises(ValueError, match="six actions"):
        list(audit.station_peaks([dict(file=file, channel="Coupling_Beam_Actions", layout="M0", state="Gravity", case="1D + 1L")]))


def test_elastic_record_needs_matching_identity_and_every_step(tmp_path):
    plan = dict(orientation="YX", level="ELASTIC_TOWER", event="Kobe", limit_state="ULS")
    result = dict(**plan, model_sha256="m", status="COMPLETED_FULL_RECORD", method="KRYLOV", accepted_s=1.,
                  record_s=1., accepted_steps=2, drift_screen=dict(X=dict(ratio=.002), Y=dict(ratio=.005)),
                  base_shear_peak_kN=dict(X=1., Y=2.))
    (tmp_path / "Completed.json").write_text(json.dumps(result))
    (tmp_path / "Inputs.json").write_text(json.dumps(dict(model_sha256="m", plan=plan)))
    path = tmp_path / "Full_Recorder_Index.json"
    index = dict(samples=3, status="COMPLETE", native=[], unread_elements=[])
    path.write_text(json.dumps(index))
    assert audit.snapshot(tmp_path, "B")[0]["Y_drift_pct"] == .5
    path.write_text(json.dumps(dict(index, samples=2)))
    with pytest.raises(ValueError):
        audit.snapshot(tmp_path, "B")
