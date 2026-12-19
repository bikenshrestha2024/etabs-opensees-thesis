"""Checks for optional beam 829 evidence in the M6 reporting snapshot."""

import ast
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery.m6_recovery_report import (
    BEAM_INPUTS,
    beam_available,
    beam_controls,
    beam_history,
    digest,
    experiments,
)


def test_newton_note_contains_unique_link_text():
    source = Path(__file__).parents[1] / "tools/kobe_recovery/m6_reports/report_m6.py"
    tree = ast.parse(source.read_text(encoding="utf8"))
    url = "https://openseespydoc.readthedocs.io/en/latest/src/newton.html"
    (note,) = [
        call
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Name)
        and call.func.id == "note"
        and len(call.args) == 4
        and ast.literal_eval(call.args[3]) == url
    ]
    body, link = map(ast.literal_eval, note.args[1:3])
    assert body.count(link) == 1


def test_missing_control_and_legacy_first_receipt(tmp_path):
    assert not beam_available(tmp_path)
    source = {
        "case": "829",
        "hashes": dict.fromkeys(BEAM_INPUTS, "actual"),
        "native": "3.8.0",
        "sy_m": 0.001,
        "vn_kN": 500,
        "history_sha256": "triangle",
    }
    receipts = {
        "Reversal829_1/Results.json": source,
        "Reversal829_2/Results.json": {**source, "smooth": False},
        "Reversal829_smooth/Results.json": {**source, "smooth": True},
    }
    # The original receipt lacks the flag. It should reach the model identity check.
    with pytest.raises(ValueError, match="control inputs"):
        beam_controls(tmp_path, receipts.__getitem__, None, "another")
    receipts["Reversal829_2/Results.json"]["history_sha256"] = "other"
    with pytest.raises(ValueError, match="triangle repeat"):
        beam_controls(tmp_path, receipts.__getitem__, None, "actual")


def test_reject_inconsistent_spring_work(tmp_path):
    path = tmp_path / "History.csv"
    path.write_text(
        "method,steps_per_leg,transient,slab,time_s,displacement_m,shear_kN,slip_m,"
        "RY_rad,free_force_kN,free_moment_kNm,balance_kN,work_kJ\n"
        "newton,10,False,True,0.04,0.0005,100,0.0001,0,0,0,0,7.5\n"
    )
    case = {
        "method": "newton",
        "steps_per_leg": 10,
        "transient": False,
        "slab": True,
        "accepted": 1,
        "code": -3,
    }
    with pytest.raises(ValueError, match="accumulated work"):
        beam_history(path, {"cases": [case]})
    with pytest.raises(ValueError, match="Incomplete beam 829 matrix"):
        beam_history(path, {"cases": []})


def test_private_beam_controls_if_available():
    folder = os.environ.get("M6_OPENING_ROOT")
    if not folder or not beam_available(root := Path(folder) / "Load_Path"):
        pytest.skip("No private beam 829 controls")
    model = digest(root / "SharedPair/XY" / BEAM_INPUTS[0])
    hashes = {}
    result = experiments(root, model, hashes)["beam829"]
    assert result["event"]["correction_over_sy"] == pytest.approx(-44.739832)
    assert [r[1:4] for r in result["summary"]] == [[0, 2, 14], [2, 12, 14]]
    assert len(result["slab"]) == 14
    for name in ("1", "2"):
        assert hashes[f"Reversal829_{name}/History.csv"] == result["triangle_sha256"]
    for name in BEAM_INPUTS:
        assert hashes["SharedPair/XY/" + name] == digest(root / "SharedPair/XY" / name)
    transient = [r for r in result["slab"] if r[1]]
    assert [r[3] for r in transient] == [10, 5, 2.5, 1.25] * 2
    assert all(r[5] == pytest.approx(1385.077318) for r in transient)
    assert transient[2][7] == pytest.approx(20.541665)
    assert transient[-1][7] == pytest.approx(21.875708)
    json.dumps(result, allow_nan=False)
