"""Studio preview uses complete accepted recorder rows and never writes to a run."""
import hashlib
import json

import pytest

from components.ui import live_nltha as live, studio_damped_nltha as ui


def _run(tmp_path):
    model = dict(base_z_m=0., nodes={"1": [0., 0.], "2": [10., 6.]}, diaphragms=[
        dict(master_xyz=[5., 3., 4.], storey_number=1, slave_node_tags=[1, 2]),
        dict(master_xyz=[5., 3., 7.8], storey_number=2, slave_node_tags=[1, 2])])
    isolated = tmp_path / "NONLINEAR_RC" / "isolated_model"
    isolated.mkdir(parents=True)
    raw = json.dumps(model).encode()
    (isolated / "OpenSees_Complete_Model_Data_V118.json").write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    reader = live._Run(tmp_path, "YX", digest)
    reader.data.mkdir()
    design = json.dumps(dict(model_sha256=digest, walls=[], steel_fy_MPa=550)).encode()
    (tmp_path / "Reinforcement_Design.json").write_bytes(design)
    (tmp_path / "Nonlinear_RC_Config.json").write_text(json.dumps(dict(
        expected_reinforcement_sha256=hashlib.sha256(design).hexdigest())))
    (reader.data / "NBC105_Annex_A_Walls.json").write_text(json.dumps(dict(
        walls=dict(openings=[], model_sha256=digest), coupling_beams={"351": dict(ln_m=2.)})))
    return reader


def test_running_edges_and_shear_keep_earlier_peaks_and_ignore_torn_row(tmp_path):
    r = _run(tmp_path)
    assert not r.read().get("peak_drift")
    path = r.data / "Building_Nonlinear_history.csv"
    path.write_bytes(("time_s,Storey_1_UX_m,Storey_1_UY_m,Storey_1_RZ_rad,Storey_2_UX_m,Storey_2_UY_m,"
                      "Storey_2_RZ_rad,base_shear_X_kN,base_shear_Y_kN\r\n"
                      "0.1,0,0,0,0.01,-0.02,0.001,-110,25\r\n0.2,0,0,0,0,0,0,50,-2").encode("utf-8-sig"))
    (r.data / "Coupling_Beam_History.csv").write_bytes(b"time_s,L351_slip_m\n0.1,-0.004\n")
    first = r.read()
    assert first["peak_drift"] == pytest.approx(dict(X=.013/3.8, Y=.025/3.8))
    assert first["base_shear_peak_kN"] == dict(X=110., Y=25.)
    assert first["wall_checks"] == dict(highest_beam_rotation_rad=.002)
    assert first["peak_top_displacement_m"] == dict(X=.01, Y=.02)            # the top floor, not the largest floor
    assert r.read() == first
    with path.open("ab") as stream:
        stream.write(b"20\r\n")
    second = r.read()
    assert second["peak_drift"] == first["peak_drift"]
    assert second["base_shear_peak_kN"] == dict(X=110., Y=220.)
    assert r.building.last == .2
    wrong = live._Run(tmp_path, "YX", "0"*64)
    assert not wrong.read()


def test_nonfinite_and_missing_never_display_zero(tmp_path):
    r = _run(tmp_path)
    path = r.data / "Building_Nonlinear_history.csv"
    path.write_bytes(b"time_s,other\n0,nan\n")
    assert not r.read()


def test_studio_preview_order_and_final_result_priority(tmp_path, monkeypatch):
    plan = dict(level="NONLINEAR_RC", event="Test", orientation="YX", limit_state="ULS", coupling_beams="HINGE")
    saved = dict(folder=tmp_path, card=dict(plan=plan), result=dict(status="RUNNING", accepted_s=.1, target_s=2.))
    monkeypatch.setattr(ui.run_health, "describe", lambda *a, **k: dict(
        reached_s=.1, state="RUNNING", pace="", remaining_hours=""))
    preview = dict(peak_drift=dict(X=.01, Y=0.), base_shear_peak_kN=dict(X=1000., Y=2000.), peak_top_displacement_m=dict(X=.5546, Y=.6928),
                   wall_checks=dict(aci_wall_shear_use=dict(PIER=.75, STOREY=.65), highest_beam_rotation_rad=.00131))
    named = lambda live: dict(zip(ui.COLUMNS, ui.result_row("M0", saved, live=live), strict=True))
    assert named({})["Drift X %"] == "Reading"
    row = named(preview)
    assert (row["Drift X %"], row["Drift Y %"]) == ("1.0000", "0.0000")
    assert (row["Vx kN"], row["Vy kN"]) == ("1,000", "2,000")
    assert (row["Wall/pier"], row["Hinge rad"]) == ("0.65/0.75", "0.00131")
    assert (row["Top X mm"], row["Top Y mm"]) == ("554.6", "692.8")
    assert "peak_drift" not in saved["result"]
    saved["result"].update(status="COMPLETED_TRUNCATED_TRIAL", peak_drift=dict(X=.012))
    row = named(preview)
    assert [row[k] for k in ("Drift X %", "Drift Y %", "Wall/pier", "Hinge rad")] == ["1.2000", "", "", ""]


def test_reader_release(tmp_path):
    run = _run(tmp_path)
    saved = dict(folder=run.root, card=dict(plan=dict(orientation="YX"), model_sha256=run.digest))
    reader = live.LivePeaks()
    try:
        assert reader.sample(saved) == {}
        next(iter(reader.entries.values()))[1].result(timeout=10)
        reader.retain(set())
        assert not reader.entries
    finally:
        reader.close()


def test_a_stopped_run_shows_how_far_it_got_and_a_finished_interval_is_no_partial_result(tmp_path, monkeypatch):
    plan = dict(level="NONLINEAR_RC", event="Test", orientation="XY", limit_state="ULS", peak_window=True)
    monkeypatch.setattr(ui.run_health, "describe", lambda *a, **k: dict(reached_s=5.3975, target_s=5.5, state="STOPPED", pace="", remaining_hours=""))
    saved = dict(folder=tmp_path, card=dict(plan=plan), result=dict(status="STOPPED BY USER"))
    row = dict(zip(ui.COLUMNS, ui.result_row("M2", saved, live=dict(peak_drift=dict(X=.0077, Y=.0093))), strict=True))
    assert (row["Status"], row["Time s"], row["Drift X %"], row["Vx kN"]) == ("STOPPED BY USER", "5.40 / 5.50", "0.7700", "")
    gate = dict(achieved_time_s=5.5, requested_duration_s=5.5, full_record_duration_s=39.98, full_record_completed=False)
    done = ui.runner.outcome(dict(status="NONLINEAR_RC_PROCESS_FINISHED", summary=dict(cases=[dict(
        completion_gate=gate, peak_roof_UX_m=.5546, peak_roof_UY_m=.6928)])))
    row = dict(zip(ui.COLUMNS, ui.result_row("M0", dict(saved, result=done)), strict=True))
    assert (row["Status"], row["Time s"], row["Top X mm"], row["Top Y mm"]) == ("Interval done", "5.50 / 5.50", "554.6", "692.8")
