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
