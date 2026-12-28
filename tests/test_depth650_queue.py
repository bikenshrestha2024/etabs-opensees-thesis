"""Exercise the research queue, link receipts and dispatch gates without starting a GUI or solver."""

import json
from types import SimpleNamespace

import pytest

from components.model import damper_hosts
from components.nonlinear_time_history import batch_execution, peak_window
from components.nonlinear_time_history import damped_outrigger as driver
from components.ui import studio_damped_nltha as queue

OPTIONS = {
    "peak_window": True,
    "limit_state": "ULS",
    "level": "NONLINEAR_RC",
    "reinforcement": "DESIGNED",
    "tolerance": 1e-7,
    "dt_s": 0.0025,
    "damping_percent": 2.5,
    "hinge_pinching": "TESTED",
    "beam_axial": 1e-5,
    "braces": "BUCKLING",
}


def _fixture(tmp_path, name="M2"):
    root = tmp_path / name
    count = {"M2": 20, "M4": 20, "M6": 40}[name]
    identity = {"model_sha256": name[1] * 64, "config_sha256": "a" * 64, "source_edb_sha256": None}
    hosts = [{"category": "BRACE", "object": str(i + 1), "nodes": [i + 1, i + 200]} for i in range(count)]
    review = {
        "layout": name,
        "identity": identity,
        "grid": [],
        "active": False,
        "proposed": [
            {
                "source_frame": h["object"],
                "node_i": i + 1,
                "node_j": i + 100,
                "parameters": {"Cd": 5200, "alpha": 0.4, "K": 362478.46104403114},
            }
            for i, h in enumerate(hosts)
        ],
    }
    path = damper_hosts.review_path(root, identity["model_sha256"])
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(review), encoding="utf8")
    cfg = root / "OpenSees_Complete_Model_Config_V118.json"
    cfg.write_text(
        json.dumps(
            {
                "member_scope": {"study": "Depth650_4000", "layout": name},
                "core_trial": {"storey_height_m": 4},
                "outrigger_layout": {"variant": name, "damped": True},
            }
        ),
        encoding="utf8",
    )
    case = SimpleNamespace(root=root, config_path=cfg, payload={"frames": hosts}, **identity)
    return case, review, path


def _plan():
    return driver.make_plan(event="Loma Prieta", orientation="XY", peak_part=1, **OPTIONS)


def test_cd_display_reads_only_damped_layouts_without_overriding_choices(tmp_path):
    entries = {"M0": {}, "M1": {}, "M3": {}, "M5": {}}
    assert queue._linked_cd(entries)[0] == "No FVD"
    for name in ("M6", "M4", "M2"):
        case, review, path = _fixture(tmp_path, name)
        entries[name] = {"root": case.root, "identity": review["identity"].copy()}
    cd, note = queue._linked_cd(entries)
    assert cd == "5200" and "M2, M4, M6" in note and "0.4" in note
    review["proposed"][0]["parameters"]["Cd"] = 4900
    path.write_text(json.dumps(review), encoding="utf8")
    assert queue._linked_cd(entries)[0] == "By layout"
    assert json.loads(path.read_bytes()) == review


@pytest.mark.parametrize("bad", ["layout", "identity", "count"])
def test_cd_display_rejects_wrong_ownership_or_inventory(tmp_path, bad):
    case, review, path = _fixture(tmp_path)
    entry = {"root": case.root, "identity": review["identity"].copy()}
    if bad == "layout":
        review["layout"] = "M4"
    if bad == "identity":
        review["identity"]["config_sha256"] = "stale"
    if bad == "count":
        review["proposed"].pop()
    path.write_text(json.dumps(review), encoding="utf8")
    with pytest.raises(ValueError, match="M2"):
        queue._linked_cd({"M2": entry})


def test_quick_queue_covers_published_parts_and_rejects_changed_work(tmp_path):
    cases = [(f"M{i}", tmp_path / f"M{i}", str(i) * 64) for i in range(7)]
    jobs = queue.make_jobs(cases, list(peak_window.STUDIED), ("XY", "YX"), OPTIONS)
    assert len(jobs) == 133
    queue._verify_quick_jobs(jobs)
    assert [(j["plan"]["event"], j["plan"]["orientation"]) for j in jobs[::7] if j["plan"]["peak_part"] == 2] == [
        ("Hector Mine", "XY"),
        ("Kobe", "XY"),
        ("Hector Mine", "YX"),
    ]
    for altered in (jobs[:-1], [jobs[0], *jobs[:-1]], jobs[::-1]):
        with pytest.raises(ValueError):
            queue._verify_quick_jobs(altered)
    for key, value in (
        ("peak_window", False),
        ("tolerance", 1e-4),
        ("dt_s", 0.005),
        ("level", "ELASTIC_TOWER"),
        ("cd_factor", 1.1),
        ("reinforcement", "TEMPLATE"),
        ("limit_state", "SLS"),
        ("host_policy", "RETAIN"),
    ):
        changed = {**jobs[-1], "plan": {**jobs[-1]["plan"], key: value}}
        with pytest.raises(ValueError):
            queue._verify_quick_jobs([*jobs[:-1], changed])


def test_dispatch_reserves_study_disk_even_for_first_worker(tmp_path, monkeypatch):
    remaining = SimpleNamespace(free=12 * 2**30 - 1)

    def space(path):
        assert path == tmp_path
        return remaining

    monkeypatch.setattr(queue.shutil, "disk_usage", space)
    q = queue.Queue()
    job = {"root": tmp_path, "plan": _plan()}
    q.add([job], 1)
    assert not q._room(job) and q.low_space and q.waiting == [job]
    remaining.free += 1
    assert q._room(job) and not q.low_space
    q.active.append(job)
    assert not q._room(job)


def test_parallel_dispatch_reserves_setup_memory_not_just_steady_state(tmp_path, monkeypatch):
    monkeypatch.setattr(queue.shutil, "disk_usage", lambda root: SimpleNamespace(free=100 * 2**30))
    monkeypatch.setattr(driver, "coupling_demand_saved", lambda *args: False)
    q = queue.Queue()
    job = {"root": tmp_path, "plan": _plan(), "model_sha256": "b" * 64}
    q.add([job], 2)
    q.active.append({**job, "process": SimpleNamespace(pid=123)})
    # 1 GiB already resident reduces the additional setup allocation by exactly that amount.
    needed = batch_execution._DESKTOP_RESERVE_BYTES + 2 * queue.SETUP_MEMORY - 2**30
    available = needed - 1

    def sample(ids):
        assert ids == [123]
        return available, [2**30]

    monkeypatch.setattr(batch_execution, "_memory_sample", sample)
    assert not q._room(job)
    available = needed
    assert q._room(job)


@pytest.mark.parametrize(("name", "count"), [("M2", 20), ("M4", 20), ("M6", 40)])
def test_nomination_replaces_every_host_once_and_never_qualifies_a_full_record(tmp_path, name, count):
    case, review, path = _fixture(tmp_path, name)
    devices = driver._nominated_quick_devices(case, review, _plan())
    assert len(devices) == len({r["tag"] for r in devices}) == count
    assert all(d["kind"] == "FVD" and d["nominal_cd"] == 5200 and d["cd_factor"] == 1 for d in devices)
    assert review == json.loads(path.read_bytes()) and review["grid"] == []
    with pytest.raises(ValueError):
        driver.select_devices(case, review)


@pytest.mark.parametrize(
    ("field", "value"),
    [("peak_window", False), ("level", "ELASTIC_TOWER"), ("host_policy", "RETAIN"), ("cd", 4500), ("cd_factor", 0.9)],
)
def test_nomination_rejects_incompatible_analysis(tmp_path, field, value):
    case, review, _ = _fixture(tmp_path)
    with pytest.raises(ValueError):
        driver._nominated_quick_devices(case, review, {**_plan(), field: value})


@pytest.mark.parametrize(
    "bad",
    ["grid", "active", "stale", "layout", "host", "missing", "nonbrace", "duplicate", "Cd", "K", "alpha", "LGap"],
)
def test_nomination_rejects_unbound_or_changed_devices(tmp_path, bad):
    case, review, _ = _fixture(tmp_path)
    leg = review["proposed"][0]
    if bad == "grid":
        review["grid"] = [{"cd": 5200, "eligible": False}]
    elif bad == "active":
        review["active"] = True
    elif bad == "stale":
        review["identity"]["model_sha256"] = "old"
    elif bad == "layout":
        review["layout"] = "M4"
    elif bad == "host":
        leg["source_frame"] = "1000"
    elif bad == "missing":
        review["proposed"].pop()
    elif bad == "nonbrace":
        case.payload["frames"][0]["category"] = "BEAM"
    elif bad == "duplicate":
        case.payload["frames"].append(case.payload["frames"][0].copy())
    else:
        leg["parameters"][bad] = 1
    with pytest.raises(ValueError):
        driver._nominated_quick_devices(case, review, _plan())


def test_v_apex_is_bound_to_released_model(tmp_path):
    case, _, _ = _fixture(tmp_path / "Cases")
    (tmp_path / "Build").mkdir()
    path = tmp_path / "Build" / "LegsM2M4M6.csv"
    path.write_text("layout,model_sha256,source,i,j,storey,bay\n"
                    f"M2,{case.model_sha256},1228,1234,7494,13,4-FG\n", encoding="utf8")
    leg = dict(source_frame="1228", node_i=1234, node_j=7494, storey=13, bay="4-FG")
    driver._verify_nominated_locations(case, "M2", [leg])
    for changed in [dict(node_j=1338), dict(bay="5-FG"), dict(storey=25)]:
        with pytest.raises(ValueError, match="endpoints"):
            driver._verify_nominated_locations(case, "M2", [leg | changed])


def test_control_health_uses_run_folder_and_rejects_wrong_process(tmp_path):
    path = tmp_path / "M0_Loma-Prieta_XY_ULS_123456_825"
    seen = []
    control = {"pid": 825, "live": True}
    assert queue._live_control(path, control, lambda folder: seen.append(folder) or True)
    assert seen == [path]
    assert not queue._live_control(path, dict(control, pid=826), lambda folder: True)
    assert not queue._live_control(path, dict(control, live=False), lambda folder: True)
    assert not queue._live_control(path, control, lambda folder: False)


def test_waiting_jobs_do_not_hide_active_or_repeat_completed_parts(tmp_path):
    pending = dict(layout="M0", pair="Kobe", direction="XY", part=2, model_sha256="a", status="WAITING")
    queue_jobs = [{"jobs": [pending, dict(pending, part=1, status="RUNNING"),
                            dict(pending, layout="M1"), dict(pending, model_sha256="b")]}]
    roots = {"M0": (tmp_path, "a")}
    assert len(list(queue._pending_rows(queue_jobs, roots, []))) == 2
    run = dict(card=dict(plan=dict(event="Kobe", orientation="XY", peak_part=1)), result=dict(status="RUNNING"))
    rows = list(queue._pending_rows(queue_jobs, roots, [("M0", run)]))
    assert rows == [("M0", "Kobe", "XY", "", "WAITING · part 2")]
    assert queue.row_span(rows[0]) == pytest.approx((26.53, 39.03, 40.94), abs=.02)

def _sensitivity_matrix():
    return [dict(layout=name, legs=legs, event=event, orientation=axis, factor=factor,
                 cd=5200, energy_error=1.e-6, force_kN=1000., speed_m_s=.03, stroke_mm=20.,
                 drift_X_percent=.4, drift_Y_percent=.4)
            for name, legs in (("M2", 20), ("M4", 20), ("M6", 40))
            for event in peak_window.STUDIED for axis in ("XY", "YX") for factor in (.85, 1., 1.15)]


@pytest.mark.parametrize("change", [dict(legs=19), dict(cd=4800), dict(energy_error=0.002),
                                    dict(stroke_mm=float("nan")), dict(force_kN=0.), dict(orientation="X")])
def test_numerical_damper_review_rejects_bad_input(change):
    rows = _sensitivity_matrix()
    rows[0].update(change)
    with pytest.raises(ValueError):
        driver._depth650_rating(rows, peak_window.STUDIED)


def test_numerical_damper_review_needs_every_layout_property_pair_and_direction():
    rows = _sensitivity_matrix()
    for bad in (rows[:-1], rows + [rows[0]], rows[:-1] + [rows[0]]):
        with pytest.raises(ValueError, match="incomplete"):
            driver._depth650_rating(bad, peak_window.STUDIED)
    grid = driver._depth650_rating(rows, peak_window.STUDIED)
    assert [r["eligible"] for r in grid] == [True, True, True]
    rows[-1]["force_kN"] = 6000.
    rows[0]["stroke_mm"] = 200.
    failed = driver._depth650_rating(rows, peak_window.STUDIED)
    assert [r["eligible"] for r in failed] == [False, True, False]
