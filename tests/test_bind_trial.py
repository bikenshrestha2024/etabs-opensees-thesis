"""Regression checks for held Trial F bindings independent of any solver."""

import csv
import hashlib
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


@pytest.fixture
def bound_case(tmp_path):
    case = tmp_path / "M5"
    case.mkdir()
    model = case / b.stage.MODEL
    cfg = case / b.stage.CONFIG
    cfg.write_text('{"outrigger_layout":{"damped":false}}')
    model.write_text(json.dumps({
        "nodes": {"1": [0, 0, 0], "2": [2, 0, 1.5]},
        "shells": [{"object": "101", "nodes": [1, 2],
                    "properties": {"material": "M45", "thickness": 0.6}}],
    }))
    job = dict(model_sha256=b.stage._sha(model), config_sha256=b.stage._sha(cfg),
               plan=dict(event="Gorkha", limit_state="ULS", orientation="XY"),
               records=[], layout="M5", baseline_run="baseline")
    return case, job


def test_empty_coupling_folder_and_malformed_links_stay_held(bound_case):
    case, job = bound_case
    (case / b.stage.RUNS / "Coupling_Beam_Demand").mkdir(parents=True)
    folder = case / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio" / job["model_sha256"] / "Motions"
    folder.mkdir(parents=True)
    (folder / "Linked_Motions.json").write_text("{")
    assert b._receipt_holds(case, job) == [
        "invalid Trial F motions", "missing coupling demand"
    ]


@pytest.mark.parametrize("defect", ["digest", "source", "cache", "identity", "time"])
def test_bound_motion_receipts(bound_case, monkeypatch, defect):
    from components.ui import opensees_studio_inputs as studio

    case, job = bound_case
    folder = case / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio" / job["model_sha256"] / "Motions"
    folder.mkdir(parents=True)
    register, rows, config = {}, [], {}
    for component, axis, peak in (("A", "x", 0.1), ("B", "y", 0.2)):
        source = case / f"{axis}.txt"
        source.write_bytes((
            "Time series matched accelerogram\nTime step: 0.01 s\nTime(sec) Acc(g)\n"
            f"0 0\n0.01 {peak}\n0.02 0\n"
        ).encode())
        config[axis + "_path"] = str(source)
        digest = b.stage._sha(source)
        register["Gorkha", component] = dict(
            component=component, event="Gorkha", matched_sha256=digest,
            matched_dt_s=0.01, matched_end_time_s=0.02, matched_pga_g=peak,
        )
        rec = dict(event="Gorkha", component=component, dt=0.01, duration=0.02,
                   source_sha256=digest)
        job["records"].append(rec)
        data = f"0.0\n{peak}\n0.0\n".encode()
        cache = hashlib.sha256(data).hexdigest()
        (folder / f"{cache}.txt").write_bytes(data)
        rows.append(dict(rec, source=str(source), content_hash=cache, npts=3))
    monkeypatch.setattr(b.stage, "BASE", case.parent)
    baseline = case / b.stage.RUNS / job["baseline_run"]
    baseline.mkdir(parents=True)
    (baseline / "Nonlinear_RC_Config.json").write_text(json.dumps(config))
    monkeypatch.setattr(studio, "EVENT_ORDER", ["Gorkha"])
    monkeypatch.setattr(studio, "register_rows", lambda: register)
    identity = dict(model_sha256=job["model_sha256"], config_sha256=job["config_sha256"],
                    source_edb_sha256=None)
    path = folder / "Linked_Motions.json"
    card = dict(schema=1, records=rows, identity=identity)
    path.write_text(json.dumps(card))
    assert b._receipt_holds(case, job) == ["missing coupling demand"]
    if defect == "digest":
        job["records"][1]["source_sha256"] = "0" * 64
    elif defect == "source":
        source.write_text("stale")
    elif defect == "cache":
        rows[1]["content_hash"] = rows[0]["content_hash"]
    elif defect == "identity":
        identity["model_sha256"] = "0" * 64
    else:
        job["records"][0]["dt"] *= 2
    path.write_text(json.dumps(card))
    assert "invalid Trial F motions" in b._receipt_holds(case, job)


@pytest.mark.parametrize("defect", [
    "model", "config", "geometry", "coverage", "mass", "support", "gravity", "demand", "site"
])
def test_coupling_demand_matches_trial_export(bound_case, monkeypatch, defect):
    from components.model import lintel_beam_hinge as hinge

    case, job = bound_case
    monkeypatch.setattr(hinge, "lintel_objects", lambda: {"101": dict(story=1, bay="W21")})
    folder = case / b.stage.RUNS / "Coupling_Beam_Demand"
    folder.mkdir(parents=True)
    site = dict(I=1.0, Z=0.35, rmu=3.5, omegau=1.4, omegas=1.2, soil="C")
    site_file = case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/Site_Values.json"
    site_file.parent.mkdir(parents=True)
    site_file.write_text(json.dumps(site))
    model, cfg = job["model_sha256"], job["config_sha256"]
    path = folder / f"ULS_TBI_{model[:12]}_{cfg[:12]}.json"
    rec = dict(
        model_data_sha256=model, model_config_sha256=cfg,
        support_case="PHYSICAL_32", seismic_mass_policy="SOURCE_DISTRIBUTED",
        basis="TBI", jamb_connection=hinge.JAMB_CONNECTION, gravity_patterns_removed=True,
        effective_modal_mass_ratio=dict(X=0.94, Y=0.93), modal_mass_gate="PASS_90_PERCENT",
        spectrum_config=dict(site, limit_state="ULS", damping=0.05),
        geometry=dict(ln_m=2, depth_m=1.5, tw_m=0.6, fck_mpa=45),
        lintels=[dict(object="101", story=1, bay="W21", vu_kN=3.0, v_X_kN=3.0,
                      v_Y_kN=1.5, governing_axis="X")],
    )
    path.write_text(json.dumps(rec))
    assert b._receipt_holds(case, job) == ["unlinked Trial F motions"]
    if defect == "model":
        rec["model_data_sha256"] = model[:12] + "0" * 52
    elif defect == "config":
        rec["model_config_sha256"] = "0" * 64
    elif defect == "geometry":
        rec["geometry"]["tw_m"] = 0.3
    elif defect == "coverage":
        rec["lintels"] = []
    elif defect == "mass":
        rec["effective_modal_mass_ratio"]["Y"] = 0.89
    elif defect == "support":
        rec["support_case"] = "legacy"
    elif defect == "gravity":
        rec["gravity_patterns_removed"] = False
    elif defect == "site":
        rec["spectrum_config"]["Z"] = 0.25
    else:
        rec["lintels"][0]["vu_kN"] = 1.5
    path.write_text(json.dumps(rec))
    assert "invalid coupling demand" in b._receipt_holds(case, job)
