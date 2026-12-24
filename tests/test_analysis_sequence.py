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


def _full_run(root, name, pair, drift, status="COMPLETE_FULL_RECORD", orientation="XY"):
    folder = root / seq.canonical_stage_folder("NLTHA") / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Progress.json").write_text(json.dumps(dict(
        status=status, variant="FVD40", orientation=orientation, limit_state="ULS",
        motion=dict(pair_id=pair), peak_drift=[drift, drift])))


def test_record_set_drift_uses_maximum_below_seven_and_requires_declared_count(tmp_path):
    from components.nbc105 import stage_checks as sc

    assert sc.nlth_record_set_drift_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
    _full_run(tmp_path, "a", "Kobe", 0.010)
    _full_run(tmp_path, "b", "Northridge", 0.020)
    _full_run(tmp_path, "c", "Other", 0.030, status="RUNNING")
    _full_run(tmp_path, "d", "Diag", 0.090, status="COMPLETE_FIVE_SECOND_DIAGNOSTIC")
    row = sc.nlth_record_set_drift_screens(tmp_path)[0]
    assert "2 of 8 records" in row["value"] and "MAXIMUM" in row["value"] and "0.0200" in row["value"]
    assert row["state"] == "SCREEN_NOT_MET" and "not met" in row["value"]


def test_record_set_drift_blocks_exactly_seven(tmp_path):
    from components.nbc105 import stage_checks as sc

    for number in range(7):
        _full_run(tmp_path, f"r{number}", f"P{number}", 0.01)
    assert sc.nlth_record_set_drift_screens(tmp_path)[0]["state"] == "NOT_CHECKED"
    _full_run(tmp_path, "r7", "P7", 0.01)
    row = sc.nlth_record_set_drift_screens(tmp_path)[0]
    assert row["state"] == "SCREEN_MET" and "8 of 8" in row["value"]


def test_scaling_and_record_count_screens(tmp_path):
    from components.nbc105 import stage_checks as sc

    assert sc.nlth_scaling_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
    assert sc.nlth_record_count_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
    folder = tmp_path / seq.canonical_stage_folder("NLTHA") / "Set"
    folder.mkdir(parents=True)
    receipt = folder / sc.INPUT_SCREEN_FILE
    good = dict(shared_pair_scale=1.2, matching_period_windows_s=dict(x=[0.15, 2.0], y=[0.17, 2.9]))
    receipt.write_text(json.dumps(good))
    assert sc.nlth_scaling_screens(tmp_path)[0]["state"] == "SCREEN_MET"
    receipt.write_text(json.dumps(dict(good, shared_pair_scale=3.5)))
    assert sc.nlth_scaling_screens(tmp_path)[0]["state"] == "SCREEN_NOT_MET"
    receipt.write_text("{}")
    assert sc.nlth_scaling_screens(tmp_path)[0]["state"] == "NOT_CHECKED"
    for pair in ("A", "B", "C"):
        _full_run(tmp_path, f"{pair}xy", pair, 0.01, orientation="XY")
        row = sc.nlth_record_count_screens(tmp_path)[0]
        assert row["state"] == ("SCREEN_MET" if pair == "C" else "SCREEN_NOT_MET")
    assert "3 pairs" in row["value"] and "declared set incomplete" in row["value"]
    _full_run(tmp_path, "Ayx", "A", 0.01, orientation="YX")
    _full_run(tmp_path, "Byx", "B", 0.01, orientation="YX")
    both = sc.nlth_record_count_screens(tmp_path)[1]
    assert (both["clause"], both["state"]) == ("9.3.2.3(c)", "NOT_CHECKED")
    assert "2 of 3 pairs" in both["value"] and "project check" in both["value"]
    _full_run(tmp_path, "Cyx", "C", 0.01, orientation="YX")
    assert sc.nlth_record_count_screens(tmp_path)[1]["state"] == "SCREEN_MET"


def test_selection_screens_read_source_gates(tmp_path):
    from components.nbc105 import stage_checks as sc

    assert sc.nlth_selection_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
    base = tmp_path / seq.canonical_stage_folder("NLTHA")

    def gate(name, **source):
        folder = base / name
        folder.mkdir(parents=True, exist_ok=True)
        record = dict(event="Kobe", target_soil="C", additional_spectral_scale=1.0)
        record.update(source)
        (folder / sc.GATE_FILE).write_text(json.dumps(dict(input_source=record)))

    gate("a")
    rows = sc.nlth_selection_screens(tmp_path)
    assert [r["state"] for r in rows] == ["SCREEN_MET", "NOT_CHECKED"]
    assert "Kobe" in rows[-1]["value"]
    gate("b", additional_spectral_scale=1.2)
    assert "SCREEN_NOT_MET" in [r["state"] for r in sc.nlth_selection_screens(tmp_path)]
    gate("b")
    (base / "g").mkdir()
    (base / "g" / sc.GATE_FILE).write_text(json.dumps(dict(input_source=dict(
        event="Gorkha", target_soil="C", additional_spectral_scale=1.0, gorkha_provenance_reviewed=False))))
    assert "SCREEN_NOT_MET" in [r["state"] for r in sc.nlth_selection_screens(tmp_path)]


def test_spectrum_fit_screen_compares_record_with_saved_target(tmp_path, monkeypatch):
    import hashlib
    from importlib import import_module

    import numpy as np
    from components.nbc105 import stage_checks as sc

    # Patch the active module even if a parity fixture loaded a temporary copy.
    spectra = import_module("components.response_spectrum.site_spectrum_and_scaling")

    assert sc.nlth_spectrum_fit_screens(tmp_path)[0]["state"] == "NO_RECEIPT"
    base = tmp_path / seq.canonical_stage_folder("NLTHA")
    base.mkdir(parents=True)
    (base / sc.INPUT_SCREEN_FILE).write_text(json.dumps(dict(
        shared_pair_scale=1.0, matching_period_windows_s=dict(x=[0.2, 2.0], y=[0.2, 2.5]))))
    target = base / "target_C.csv"
    target.write_text("T_s,Sa_g\n0.0,1.0\n6.0,1.0\n")
    (base / sc.TARGET_METADATA_FILE).write_text(json.dumps(dict(
        target_files=dict(C=str(target)),
        target_files_sha256=dict(C=hashlib.sha256(target.read_bytes()).hexdigest()))))
    _full_run(tmp_path, "r", "Kobe", 0.01)
    progress = base / "r" / "Progress.json"
    progress.write_text(json.dumps(dict(status="COMPLETE_FULL_RECORD", motion=dict(
        pair_id="Kobe", x_path="x.txt", y_path="y.txt"))))
    monkeypatch.setattr(spectra, "_read_record", lambda path: (np.zeros(10), 0.01))
    monkeypatch.setattr(spectra, "response_spectrum_5pct", lambda a, dt, periods: np.full(len(periods), 0.5))
    row = sc.nlth_spectrum_fit_screens(tmp_path)[0]
    assert row["state"] == "SCREEN_MET" and "2.000" in row["value"], row
    monkeypatch.setattr(spectra, "response_spectrum_5pct", lambda a, dt, periods: np.full(len(periods), 0.1))
    assert sc.nlth_spectrum_fit_screens(tmp_path)[0]["state"] == "SCREEN_NOT_MET"
    target.write_text("T_s,Sa_g\n0.0,2.0\n")
    assert sc.nlth_spectrum_fit_screens(tmp_path)[0]["state"] == "NOT_CHECKED"
