"""Regression checks for held Trial F bindings independent of any solver."""

import csv
import io
import json
from copy import deepcopy

import pytest

from tools.preview50_queue import bind_trial as b


def _pairs():
    jobs, rows = [], []
    for n, (layout, event) in enumerate(b.stage.ORDER, start=1):
        job_id = f"{layout}_{event.replace(' ', '-')}_XY_ULS_1"
        jobs.append(
            {
                "layout": layout,
                "id": job_id,
                "state": "HELD",
                "model_sha256": layout,
                "config_sha256": "cfg",
                "parent_sha256": "p36",
                "parent_config_sha256": "p36_cfg",
                "baseline_run": job_id + "_p36",
                "baseline_plate_channels": 6,
            }
        )
        rows.append(
            {
                "priority": str(n),
                "job": "F_" + job_id,
                "status": "HELD",
                "parent": layout,
                "target_sha256": "",
                "trial_sha256": b.TRIAL_SHA,
                "manifest_sha256": b.HELD_SHA,
                "baseline": job_id + "_p36",
                "recorders": "6",
            }
        )
    return rows, jobs


@pytest.mark.parametrize(
    "field",
    [
        "priority",
        "job",
        "parent",
        "target_sha256",
        "trial_sha256",
        "manifest_sha256",
        "baseline",
        "recorders",
        "status",
    ],
)
def test_reject_rebound_or_edited_rows(field):
    rows, jobs = _pairs()
    b._match(rows, jobs)
    rows[1][field] = "edited"
    with pytest.raises(ValueError):
        b._match(rows, jobs)


def test_duplicate_or_missing_sources():
    rows, jobs = _pairs()
    with pytest.raises(ValueError):
        b._match(rows[:-1], jobs[:-1])
    with pytest.raises(ValueError):
        b._match(rows[:1] * 14, jobs[:1] * 14)


def test_actual_schedule_mapping_and_unchanged_others():
    data = b._schedule()
    assert len(data) == 66
    assert sum(dim == (1250, 1250) for dim in data.values()) == 56
    widths = {str(i): 650 for i in range(750)}
    depths = {str(i): 1050 for i in range(750)}
    original = {"beam_widths_mm": widths, "beam_depths_mm": depths}
    expected = deepcopy(original)
    expected["beam_widths_mm"]["259"] = expected["beam_depths_mm"]["259"] = 1250
    b._dimensions(original, expected, {"259": (1250, 1250)})
    expected["beam_depths_mm"]["1"] = 1250
    with pytest.raises(ValueError):
        b._dimensions(original, expected, {"259": (1250, 1250)})


def test_outputs_append_only_and_readback(tmp_path):
    target = tmp_path / "Matched"
    files = {"manifest": b"{}\n", "table": b"r1\nr2\n"}
    b._files(target, files, True)
    b._files(target, files, False)
    with pytest.raises(FileExistsError):
        b._files(target, files, True)
    (target / "table").write_bytes(b"r1\n")
    with pytest.raises(ValueError):
        b._files(target, files, False)


def test_held_target_separate_from_parent():
    rows, jobs = _pairs()
    before = deepcopy(rows)
    targets = {
        f"M{i}": {
            "model_sha256": str(i) * 64,
            "config_sha256": str(9 - i) * 64,
            "build_sha256": "a" * 64,
            "pairs_sha256": None,
            "fvd_nomination_sha256": None,
        }
        for i in range(7)
    }
    data, content = b._bound(rows, {"jobs": jobs, "build_pin": "preview"}, targets)
    result = list(csv.DictReader(io.StringIO(content.decode())))
    assert rows == before
    assert len(data["jobs"]) == len(result) == 14
    assert result[0]["job"] == data["jobs"][0]["id"] == "F_M5_Gorkha_XY_ULS_1"
    assert result[0]["target_sha256"] == "5" * 64
    assert result[0]["parent"] == "M5"
    assert all(r["status"] == "HELD" for r in result)
    assert all(j["state"] == "HELD" and j["check"][-1] == j["id"] for j in data["jobs"])


def test_geometry_must_be_bound_to_actual_export(tmp_path):
    model = tmp_path / "model.json"
    beams = [
        {
            "object": str(i),
            "category": "BEAM",
            "nodes": [i, i + 1],
            "physical_width_m": 0.65,
            "physical_depth_m": 1.05,
            "properties": {"A": 0.65 * 1.05},
        }
        for i in range(750)
    ]
    columns = [
        {
            "object": str(i),
            "category": "COLUMN",
            "physical_width_m": 1.3,
            "physical_depth_m": 1.3,
            "properties": {},
        }
        for i in range(450)
    ]
    cfg = {
        k: {str(i): val for i in range(750)}
        for k, val in (("beam_widths_mm", 650), ("beam_depths_mm", 1050))
    }
    model.write_text(
        json.dumps(
            {
                "config_sha256": "native",
                "nodes": {},
                "frames": beams + columns,
                "shells": [],
            },
            indent=2,
        )
    )
    b._geometry(model, cfg, "native", [], [])
    with pytest.raises(ValueError, match="config"):
        b._geometry(model, cfg, "stale", [], [])
    cfg["beam_depths_mm"]["259"] = 1250
    with pytest.raises(ValueError, match="beam geometry"):
        b._geometry(model, cfg, "native", [], [])


@pytest.mark.parametrize(
    "key", ["full_D_L_kN", "capacity_D_halfL_kN", "active_Table5_kN", "live_kN"]
)
def test_load_ledgers_keep_their_separate_bases(key):
    p = {
        "live_kN": 100,
        "dead_kN": 1000,
        "full_D_L_kN": 1100,
        "capacity_D_halfL_kN": 1050,
        "active_Table5_kN": 1030,
    }
    revised = {k: v + 10 for k, v in p.items()}
    revised.update(live_kN=100, net_change_kN=10)
    b._loads(p, revised)
    revised[key] += 1
    with pytest.raises(ValueError, match="self-weight"):
        b._loads(p, revised)
