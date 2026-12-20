"""Small arithmetic tests plus optional read-only Direct archive verification."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_wall_audit as audit


def section():
    cage = {
        "core_area_fraction": 0.5,
        "confined_fcc_mpa": 60.0,
        "confined_eps_cc": 0.009,
    }
    row = {
        "covered_panel_width_fraction": 0.8,
        "effective_core_depth_m": 0.24,
        "outer_concrete_each_m": 0.17556,
        "total_thickness_m": 0.6,
        "confined_peak_mpa": 60.0,
        "confined_peak_strain": 0.009,
        "confined_initial_modulus_mpa": 33000.0,
        "compression_shape": 33000 / (33000 - 60 / 0.009),
        "ultimate_strain_verified": False,
    }
    return cage, row


def test_equivalent_layer_thickness_is_independent_evidence():
    cage, row = section()
    assert audit.verify_section(row, cage, 0.6, 33000.0, 0.0148) == pytest.approx(
        (0.8, 0.00888)
    )
    with pytest.raises(ValueError, match="steel"):
        audit.verify_section(row, cage, 0.6, 33000.0, 0.01361)


@pytest.mark.parametrize(
    "key,value",
    [
        ("covered_panel_width_fraction", 0.7),
        ("confined_peak_mpa", 61),
        ("confined_peak_strain", 0.01),
        ("outer_concrete_each_m", float("nan")),
        ("ultimate_strain_verified", True),
        ("compression_shape", 0),
    ],
)
def test_changed_panel_rejected(key, value):
    cage, row = section()
    row[key] = value
    with pytest.raises(ValueError):
        audit.verify_section(row, cage, 0.6, 33000.0, 0.0148)


def test_orientation_and_input_hashes_must_match(tmp_path):
    direct = tmp_path / "case" / "study" / "path" / "Step_Trials" / "Direct"
    direct.mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        audit.audit(direct, tmp_path)
    assert audit.fingerprint({"a": "1", "b": "2"}) == audit.fingerprint(
        {"b": "2", "a": "1"}
    )
    assert audit.fingerprint({"a": "1"}) != audit.fingerprint({"a": "2"})


def test_differing_yx_panel_file_fails_before_parsing(monkeypatch, tmp_path):
    direct = tmp_path / "case" / "study" / "path" / "Step_Trials" / "Direct"
    monkeypatch.setattr(
        audit,
        "digest",
        lambda p: "different" if p == direct / "YX" / audit.PANELS else "same",
    )
    with pytest.raises(ValueError, match="XY and YX differ at Confined_Wall_Panels"):
        audit.sources(direct, tmp_path)


def test_exclusive_private_destination(tmp_path):
    out = tmp_path / "Window_245_345"
    out.mkdir()
    dest = audit.publish(tmp_path, {"status": "example"})
    assert dest == out / "Wall_Audit.json"
    with pytest.raises(FileExistsError):
        audit.publish(tmp_path, {"status": "changed"})
    assert json.loads(dest.read_bytes()) == {"status": "example"}


@pytest.mark.skipif(
    not os.getenv("M6_OPENING_ROOT") or not os.getenv("KOBE_WORKER_REPO"),
    reason="Private Direct archives",
)
def test_direct_archives_and_pinned_worker(monkeypatch):
    direct = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
    repo = Path(os.environ["KOBE_WORKER_REPO"])
    report = audit.audit(direct, repo)
    assert report["status"] == "WALL_INPUT_DISCREPANCY"
    assert report["totals"]["boundary_panels"] == 3000
    assert report["totals"]["web_panels"] == 1250
    assert len(report["areas"]) == 275
    assert report["totals"]["boundary_area_m2"] == pytest.approx(1292.0)
    assert report["comparison"]["steel_equivalent_mm"]["derived"] == pytest.approx(8.88)
    assert report["comparison"]["steel_equivalent_mm"]["generic"] == pytest.approx(
        8.16814, abs=1e-5
    )
    json.dumps(report, allow_nan=False)
    monkeypatch.setattr(audit, "LOCK", "0" * 64)
    with pytest.raises(ValueError, match="fingerprint"):
        audit.audit(direct, repo)
