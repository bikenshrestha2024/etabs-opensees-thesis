"""M6 screening, stale ETA and false completion protections."""

import json
import pytest
from tools.kobe_recovery.m6_checks import validate, terminal


def trial():
    groups = {
        n: dict(
            total_units=c,
            Cd=6283 if n == "C" else 5471,
            model=20870,
            K=362478.46,
            alpha=0.4,
            force_limit_kN=3000,
            stroke_limit_mm=125,
            allowance_mm=10,
        )
        for n, c in zip("CDEF", (8, 12, 8, 12))
    }
    links = [
        dict(
            group=n,
            level=13 if n in "CD" else 25,
            axis="X" if n in "CE" else "Y",
            tag=i * 20 + j,
            nodes=[j, j + 1],
            plan_chord=((1, 0), (2, 0)),
        )
        for i, (n, g) in enumerate(groups.items())
        for j in range(g["total_units"])
    ]
    plan = dict(groups=groups, links=links, bound="nominal")
    rows = [
        dict(
            direction=o,
            coefficient_scale=s,
            tag=l["tag"],
            group=l["group"],
            force_kN=1800.0,
            speed_mps=0.1,
            stroke_mm=30.0,
            max_step_force_diff_ratio=0.0001,
            alpha=0.4,
            Cd=5471 * s,
            stiffness=362478.46,
        )
        for o in ("XY", "YX")
        for s in (0.85, 1, 1.15)
        for l in links
    ]
    return plan, rows


def test_screen_links_after_json_round_trip():
    plan, rows = trial()
    original = json.loads(json.dumps(plan))
    result = validate(plan, original, rows)
    assert result["C"]["Cd"] == 5471 and result["C"]["screen_travel_mm"] == 40
    assert original["groups"]["C"]["Cd"] == 6283
    assert set(result) == set("CDEF")


@pytest.mark.parametrize(
    "issue",
    ["force", "travel", "speed", "duplicate", "missing", "map", "alpha", "dt", "model"],
)
def test_no_selection_from_bad_screen(issue):
    plan, rows = trial()
    original = json.loads(json.dumps(plan))
    if issue == "force":
        rows[0]["force_kN"] = 3001
    if issue == "travel":
        rows[0]["stroke_mm"] = 116
    if issue == "speed":
        rows[0]["speed_mps"] = 0.20
    if issue == "duplicate":
        rows[0] = rows[1]
    if issue == "missing":
        rows.pop()
    if issue == "map":
        plan["links"][0]["nodes"].reverse()
    if issue == "alpha":
        rows[-1]["alpha"] = 0.5
    if issue == "dt":
        rows[-1]["max_step_force_diff_ratio"] = float("nan")
    if issue == "model":
        plan["groups"]["C"]["model"] = 20880
    with pytest.raises(ValueError):
        validate(plan, original, rows)


def test_eta_takes_only_live_accepted_steps():
    pytest.importorskip("psutil")
    from tools.kobe_recovery.m6_live import estimate

    assert estimate([], 100, 0, 0, "DYNAMIC", 30) is None
    assert estimate([], 100, 1, 181, "DYNAMIC", 30) is None
    assert estimate([], 100, 1, 2, "INTERRUPTED", 30) is None
    assert estimate([], 100, 1, 2, "DYNAMIC", 30) == pytest.approx(39.94 * 30)


def test_three_confirmed_clocks_required():
    p = dict(
        full_record=True,
        accepted_s=40.94,
        energy={"status": "PASS"},
        status="FULL SOLVER COMPLETE",
    )
    checkpoints = [
        dict(time_s=t, energy={"status": "PASS"}, motion_checked=True)
        for t in (3.31, 5.0, 40.94)
    ]
    assert terminal(p, checkpoints)
    assert not terminal(p, checkpoints[:-1])
    assert not terminal(dict(p, full_record=False), checkpoints)
    checkpoints[-1]["energy"]["status"] = "FAIL"
    assert not terminal(p, checkpoints)


def test_terminal_near_machine_roundoff_still_needs_valid_checkpoints():
    p = dict(
        status="FULL SOLVER COMPLETE",
        full_record=True,
        accepted_s=40.94,
        energy={"status": "PASS"},
    )
    checks = [
        dict(time_s=t - 1.0e-12, motion_checked=True, energy={"status": "PASS"})
        for t in [3.31, 5, 40.94]
    ]
    assert terminal(p, checks)
    assert not terminal(dict(p, failure="work mismatch"), checks)
    checks[1]["time_s"] = 4.99
    assert not terminal(p, checks)


def test_piston_travel_excludes_simultaneous_series_spring():
    from tools.kobe_recovery.m6_checks import piston_mm

    assert piston_mm(0.012, 1000, 100000) == pytest.approx(2.0)
    assert piston_mm(-0.009, -1100, 100000) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        piston_mm(0, 0, float("nan"))


def test_prefix_stops_before_trial_rows(tmp_path):
    from tools.kobe_recovery.m6_results import values, scalar

    f = tmp_path / "t.csv"
    f.write_text("time_s,force\n0,0\n0.01,1.1\n0.02,nan\n")
    assert [scalar(r, "force") for _, r in values(f, 0.01)] == [0.0, 1.1]
    with pytest.raises(ValueError):
        [scalar(r, "force") for _, r in values(f, 0.02)]


def test_attempt_identity_and_publication_trigger(tmp_path):
    from tools.kobe_recovery.m6_publish import triggers

    root = tmp_path.resolve()
    p = root / "Pair.json"
    p.write_text(json.dumps(dict(XY="XY_02", YX="YX")))
    for axis, t in [("XY_02", 3.31), ("YX", 3.309)]:
        (root / axis).mkdir()
        (root / axis / "Progress.json").write_text(
            json.dumps(dict(status="DYNAMIC", accepted_s=t))
        )
    actual = triggers(root)
    assert actual["XY"][-1] == 1 and actual["YX"][-1] == 1
    checks = root / "XY_02/Kobe_Checkpoints.json"
    gate = dict(
        time_s=3.31, samples=350, motion_checked=True, energy={"status": "PASS"}
    )
    checks.write_text(json.dumps({"3.31": gate}))
    assert triggers(root)["XY"][-1] == 3.31
    gate["energy"]["status"] = "FAIL"
    checks.write_text(json.dumps({"3.31": gate}))
    assert triggers(root)["XY"][-1] == 1
    for name in ["XY_02", "../YX", "YX/../YX", "M6"]:
        p.write_text(json.dumps(dict(XY="XY_02", YX=name)))
        with pytest.raises(ValueError):
            triggers(root)


def test_final_rejections_logged_after_last_accepted_state(tmp_path):
    from tools.kobe_recovery.m6_checks import rejected_count

    receipt = dict(failed_attempts=1, status="FAILED")
    log = tmp_path / "Rejected_Iterations.csv"
    log.write_text("failure_index\n1\n2\n3\n")
    assert rejected_count(tmp_path, receipt) == 3
    assert rejected_count(tmp_path, dict(receipt, status="DYNAMIC")) == 3
    log.write_text("failure_index\n1\n2\n3")
    assert rejected_count(tmp_path, dict(receipt, status="DYNAMIC")) == 2
    log.write_text("failure_index\n1\n3\n")
    with pytest.raises(ValueError):
        rejected_count(tmp_path, receipt)
