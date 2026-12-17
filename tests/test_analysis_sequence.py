"""Analysis sequence: order, blocking rules and read-only status."""

import json

from components.model import analysis_sequence as seq


def _run(root, stage, name="Case_1"):
    folder = root / seq.canonical_stage_folder(stage) / name
    folder.mkdir(parents=True)
    (folder / "result.json").write_text("{}", encoding="utf-8")


def test_empty_export_starts_with_gravity_and_blocks_the_rest(tmp_path):
    result = seq.plan(tmp_path)
    states = {row["stage"]: row["state"] for row in result["rows"]}
    assert [row["stage"] for row in result["rows"]] == ["GRAVITY", "MODAL", "ESM", "MRSM", "LTHA", "NLTHA"]
    assert states == {"GRAVITY": "READY", "MODAL": "BLOCKED", "ESM": "BLOCKED", "MRSM": "BLOCKED",
                      "LTHA": "BLOCKED", "NLTHA": "BLOCKED"}
    assert result["next"] == "GRAVITY"
    assert not list(tmp_path.iterdir())  # nothing is created


def test_saved_stages_unlock_the_next_ones_and_linear_history_never_blocks_nonlinear(tmp_path):
    _run(tmp_path, "GRAVITY")
    _run(tmp_path, "MODAL")
    result = seq.plan(tmp_path)
    states = {row["stage"]: row["state"] for row in result["rows"]}
    assert states["GRAVITY"] == states["MODAL"] == "SAVED"
    assert states["ESM"] == states["MRSM"] == states["LTHA"] == states["NLTHA"] == "READY"
    assert result["next"] == "ESM"
    nl = result["rows"][-1]
    assert nl["blocked_by"] == [] and nl["recommended"] == ["LTHA"]


def test_nonlinear_waits_for_gravity_and_modal(tmp_path):
    _run(tmp_path, "GRAVITY")
    nl = seq.plan(tmp_path)["rows"][-1]
    assert nl["state"] == "BLOCKED" and nl["blocked_by"] == ["MODAL"]


def test_sidecars_hidden_files_and_logs_are_not_runs(tmp_path):
    folder = tmp_path / seq.canonical_stage_folder("GRAVITY")
    folder.mkdir()
    for name in ("a.processing.json", ".hidden", "run.log"):
        (folder / name).write_text("x", encoding="utf-8")
    assert seq.saved_runs(tmp_path, "GRAVITY") == 0
    (folder / "Case_1").mkdir()
    assert seq.saved_runs(tmp_path, "GRAVITY") == 1


def test_setup_summary_reads_layout_and_wall_sets(tmp_path):
    assert seq.model_setup(tmp_path)["layout"].startswith("M0")
    config = dict(outrigger_layout=dict(variant="M5", storeys=[15], belt=True, cap=True, damped=False))
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps(config), encoding="utf-8")
    assert seq.model_setup(tmp_path)["layout"] == "M5 · outrigger Storey 15 · belt · cap"


def test_stage_clause_map_matches_register_and_never_certifies():
    from components.nbc105 import stage_checks as sc

    assert list(sc.STAGE_CLAUSES) == list(seq.STAGES)
    for stage in seq.STAGES:
        result = sc.stage_checks("/nonexistent", stage)
        assert all(c["title"] != "NOT IN REGISTER" for c in result["clauses"]), stage
        assert all(c["approval"] == "OPEN" for c in result["clauses"])
        assert "not engineering acceptance" in result["disclaimer"]


def test_modal_and_time_step_screens_read_receipts(tmp_path):
    from components.nbc105 import stage_checks as sc

    modal = tmp_path / seq.canonical_stage_folder("MODAL") / "Case"
    modal.mkdir(parents=True)
    rows = [dict(mode=1, period_s=1.5, UX_participation_percent=90.0, UY_participation_percent=1.0),
            dict(mode=2, period_s=1.2, UX_participation_percent=1.0, UY_participation_percent=90.0)]
    (modal / sc.MODAL_FILE).write_text(json.dumps(dict(
        target_directional_mass_percent=90.0, cumulative_UX_percent=91.0, cumulative_UY_percent=85.0,
        returned_modes=2, modes_at_or_above_33_Hz=[], first_mode_reaching_target=dict(X=1, Y=2), rows=rows)))
    states = {s["item"]: s["state"] for s in sc.stage_checks(tmp_path, "MODAL")["screens"]}
    assert states["Directional modal mass X"] == "SCREEN_MET"
    assert states["Directional modal mass Y"] == "SCREEN_NOT_MET"
    nl = tmp_path / seq.canonical_stage_folder("NLTHA") / "Run"
    nl.mkdir(parents=True)
    (nl / "Progress.json").write_text(json.dumps(dict(motion=dict(runtime_dt_s=0.005))))
    assert sc.stage_checks(tmp_path, "NLTHA")["screens"][0]["state"] == "SCREEN_MET"
    (nl / "Progress.json").write_text(json.dumps(dict(motion=dict(runtime_dt_s=0.02))))
    assert sc.stage_checks(tmp_path, "NLTHA")["screens"][0]["state"] == "SCREEN_NOT_MET"


def test_drift_and_pdelta_screens_read_run_receipts(tmp_path):
    from components.nbc105 import stage_checks as sc

    run = tmp_path / seq.canonical_stage_folder("NLTHA") / "Run"
    run.mkdir(parents=True)
    path = run / "Progress.json"
    path.write_text(json.dumps(dict(limit_state="ULS", peak_drift=[0.01, 0.02],
                                    signed_initial_earthquake_pdelta="NOT_RUN")))
    assert sc.nlth_drift_screens(tmp_path)[0]["state"] == "SCREEN_MET"
    assert sc.nlth_pdelta_screens(tmp_path)[0]["state"] == "SCREEN_NOT_MET"
    path.write_text(json.dumps(dict(limit_state="ULS", peak_drift=[0.01, 0.03])))
    assert sc.nlth_drift_screens(tmp_path)[0]["state"] == "SCREEN_NOT_MET"
    assert sc.nlth_pdelta_screens(tmp_path)[0]["state"] == "NOT_CHECKED"
    path.write_text(json.dumps(dict(status="RUNNING")))
    assert sc.nlth_drift_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
