"""Kobe retry ordering, endpoint work and separate Studio timing context."""

import importlib.util
import json
from pathlib import Path

import pytest

from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder
from components.nonlinear_time_history.runner_and_gui import (
    _advance_nonlinear_interval,
    _configure_nonlinear_transient,
    _rebuild_transient_after_rejection,
)


def test_stopped_snapshot_requires_matching_worker_and_survives_timeout(tmp_path):
    from tools.kobe_recovery import recovery

    pytest.importorskip("psutil")

    state = {
        "layout": "M0",
        "orientation": "YX",
        "status": "DYNAMIC",
        "target_s": 40.94,
        "worker_pid": 2147483646,
        "accepted_s": 2.505,
    }
    (tmp_path / "Progress.json").write_text(json.dumps(state))
    receipt = tmp_path / "Interruption.json"
    receipt.write_text(
        json.dumps({**state, "status": "INTERRUPTED", "accepted_s": 2.0})
    )
    assert recovery.observe("M0 YX", tmp_path, {}, 0)[1] != "INTERRUPTED"
    receipt.write_text(json.dumps({**state, "status": "INTERRUPTED"}))
    row = recovery.observe("M0 YX", tmp_path, {}, 0)
    assert row[1:3] == ["INTERRUPTED", "2.5050000"] and row[-2:] == ["", ""]
    data = {"observed": 1_700_000_000, "reference": [row], "queue": []}
    assert "overdue" in recovery.render(data)
    assert "overdue" not in recovery.render({**data, "finished": True})


def test_small_native_replay_matches_two_preselected_half_steps():
    ops = pytest.importorskip("openseespy.opensees")

    def run(steps, opt_in):
        ops.wipe()
        ops.model("basic", "-ndm", 1, "-ndf", 1)
        ops.node(1, 0.0)
        ops.node(2, 0.0)
        ops.fix(1, 1)
        ops.mass(2, 1.0)
        ops.uniaxialMaterial("Steel01", 1, 9.0e-7, 100.0, 0.02)
        ops.element("zeroLength", 1, 1, 2, "-mat", 1, "-dir", 1)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 0.055)
        # One iteration deliberately creates a rejection for a 10 ms step.
        # The study keeps its independent 48-iteration setting.
        kw = dict(tolerance=1.0e-8, max_iterations=1, linear_solver="UmfPack")
        _configure_nonlinear_transient(ops, **kw)
        diag = dict(
            convergence_tolerance=1.0e-8,
            convergence_max_iterations=1,
            efficient_recovery=True,
            early_algorithm_fallback=True,
            recovery_strategy="LINE_SEARCH_ON_SUBDIVISION",
            bisect_after_line_search=opt_in,
        )
        rows = []
        rejects = []

        def retry():
            rejects.append((ops.getTime(), diag["last_failed_algorithm"]))
            _rebuild_transient_after_rejection(ops, diag, **kw)

        def accept():
            rows.append(
                (
                    ops.getTime(),
                    ops.nodeDisp(2, 1),
                    ops.nodeVel(2, 1),
                    ops.eleForce(1, 2),
                    ops.testNorm()[ops.testIter() - 1],
                )
            )

        for dt in steps:
            _advance_nonlinear_interval(
                ops,
                dt,
                max_depth=5,
                diagnostics=diag,
                on_accept=accept,
                on_reject=retry,
            )
        return rows, rejects, diag

    try:
        rows, rejected, d = run([0.01], True)
        reference, _, _ = run([0.005, 0.005], False)
        baseline, earlier, _ = run([0.01], False)
        assert rejected == [(0.0, "Newton"), (0.0, "NewtonLineSearch")]
        assert earlier == rejected + [(0.0, "KrylovNewton")]
        assert d["early_cutbacks"] == 1 and d["retry_analysis_rebuilds"] == 2
        assert rows == reference == baseline
        assert [r[0] for r in rows] == [0.005, 0.01]
        assert all(0 < r[-1] < 1.0e-8 for r in rows)
    finally:
        ops.wipe()


def test_packed_work_matches_independent_endpoint_sums():
    class Domain:
        k = 0

        def getNodeTags(self):
            return (1, 2, 3, 4)

        def eleNodes(self, tag):
            return (1, 2, 3, 4) if tag == 1 else (3, 2)

        def nodeDisp(self, node):
            return [node * 0.11 + self.k * 0.21, node * self.k**2 * 0.12]

        def nodeMass(self, node, dof):
            return 0.0

        def eleForce(self, tag):
            return [
                (-1.0) ** i * (0.31 * i - 1.37 * self.k)
                for i in range(len(self.eleNodes(tag)) * 2)
            ]

    ops = Domain()
    rec = EnergyBalanceRecorder(
        ops, structural_tags=[1], device_tags=[2], ground_accel={}
    )
    rec.start()
    totals = dict(strain=0.0, device=0.0)
    for k in (1, 3, -2, 0):
        old = [
            (ops.eleForce(t), [v for n in ops.eleNodes(t) for v in ops.nodeDisp(n)])
            for t in (1, 2)
        ]
        ops.k = k
        rec.step(rec.rows[-1]["time_s"] + 0.01)
        for t, key in enumerate(totals, 1):
            force, u = old[t - 1]
            current = [v for n in ops.eleNodes(t) for v in ops.nodeDisp(n)]
            du = [v - u0 for v, u0 in zip(current, u)]
            totals[key] += 0.5 * (
                sum(f * x for f, x in zip(force, du))
                + sum(f * x for f, x in zip(ops.eleForce(t), du))
            )
            # The recorder sums the same products as one vector, so only the last digits may differ.
            assert rec.energy[key] == pytest.approx(totals[key], rel=1e-13, abs=1e-13)


def tool(name):
    file = (
        Path(__file__).resolve().parents[1] / "tools" / "kobe_recovery" / (name + ".py")
    )
    spec = importlib.util.spec_from_file_location("kobe_" + name, file)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def test_eta_requires_cpu_and_charges_unaccepted_attempts():
    observer = tool("recovery")
    assert observer.estimate(2.0, 40.0, 100.0, 20.0, True) == 2280.0
    assert observer.estimate(2.0, 40.0, 100.0, 20.0, False) is None
    for t in (0.0, 0.01, 40.0, float("nan")):
        assert observer.estimate(t, 40.0, 100.0, 20.0, True) is None


def test_studio_timing_banner_is_idempotent_and_bound_to_layout(tmp_path):
    observer = tool("recovery")
    sha = "a" * 64
    home = tmp_path.resolve()
    page = (
        home
        / "Layouts"
        / "M2"
        / "09_SOFTWARE_DIAGNOSTICS"
        / "OpenSees_Studio"
        / sha
        / "Linked_Analysis_Results.html"
    )
    page.parent.mkdir(parents=True)
    (home / "Layouts" / "M2_Direct_Verified.json").write_text(
        json.dumps(dict(layout="M2", model_sha256=sha))
    )
    page.write_text("<h1>Test</h1>stale")
    with pytest.raises(ValueError):
        observer.link(page, "M2", home)
    page.write_text("<h1>Test</h1>" + sha)
    observer.link(page, "M2", home)
    (home / "Edge_Beams/Gravity").mkdir(parents=True)
    (home / "Edge_Beams/Gravity/Gravity.html").write_text("<h1>Gravity</h1>")
    (home / "Edge_Beams" / "Edge_Review.html").write_text("<h1>Beam trial</h1>")
    observer.link(page, "M2", home)
    observer.link(page, "M2", home)
    assert page.read_text(encoding="utf8").count("Edge_Review.html") == 1
    assert page.read_text(encoding="utf8").count("Gravity/Gravity.html") == 1
    assert page.read_text().count(observer.MARKER) == 1
    with pytest.raises(ValueError):
        observer.link(page.with_name("alternate.html"), "M2", home)


def test_directional_mass_is_independent_of_response_combination():
    from components.nbc105.clause_07_modal_response_spectrum import (
        srss_close_mode_groups,
        cqc_correlation_matrix,
        srss,
    )
    from components.model.lintel_demand_opensees import cqc_combine

    freq = [1.0, 1.1, 1.21, 4.0]
    groups = srss_close_mode_groups(freq)
    modal_mass = [60.0, 12.0, 8.0, 11.0]
    response = [30.0, -6.0, 4.0, 1.0]
    assert [list(g) for g in groups] == [[0, 1, 2], [3]]
    grouped = srss([sum(abs(response[i]) for i in g) for g in groups])
    combined = cqc_combine(response, cqc_correlation_matrix(freq, 0.05))
    assert grouped != pytest.approx(combined)
    assert sum(modal_mass) == 91.0


def test_modal_audit_validates_inventory_and_cumulative_rows(tmp_path):
    import csv

    audit = tool("mode_audit")
    layouts = tmp_path / "Layouts"
    files = []
    for i, count in enumerate([0, 0, 20, 0, 20, 0, 40]):
        k = f"M{i}"
        case = layouts / k
        base = case / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"
        base.mkdir(parents=True)
        model = case / "OpenSees_Complete_Model_Data_V118.json"
        config = case / "OpenSees_Complete_Model_Config_V118.json"
        model.write_text(k)
        config.write_text("test")
        sha = audit.digest(model)
        (layouts / f"{k}_Direct_Verified.json").write_text(
            json.dumps(dict(model_sha256=sha, tags=list(range(count))))
        )
        if not i:
            dest = base / "Modal_96"
            dest.mkdir()
            cfg = dict(
                soil="C",
                Z=0.35,
                I=1.0,
                damping=0.05,
                limit_state="ULS",
                rmu=3.5,
                omegau=1.4,
                omegas=1.2,
            )
            (dest / "Demand.json").write_text(json.dumps(dict(spectrum_config=cfg)))
            (dest / "Verified.json").write_text(
                json.dumps(dict(layout=k, demand=audit.digest(dest / "Demand.json")))
            )
        for n in [0, count] if count else [0]:
            dest = base / ("DeviceMass_96" if n else "Mass_96")
            dest.mkdir()
            a = dict(
                project_mass_t=100.0,
                free_mass_t=99.0,
                fixed_edge_mass_t=1.0,
                projection_balance_t=0.0,
                first_project_90=90,
                captured_t=96.0,
            )
            (dest / "Participation.json").write_text(
                json.dumps(
                    dict(
                        layout=k,
                        model_sha256=sha,
                        config_sha256=audit.digest(config),
                        device_count=n,
                        nmodes=96,
                        X=a,
                        Y=a,
                    )
                )
            )
            rows = []
            for j in range(1, 97):
                rows.append(
                    dict(
                        layout=k,
                        mode=j,
                        frequency_Hz=j / 5.0,
                        period_s=5.0 / j,
                        X_modal_t=1.0,
                        Y_modal_t=1.0,
                        X_project_pct=j,
                        Y_project_pct=j,
                        X_free_pct=100 * j / 99,
                        Y_free_pct=100 * j / 99,
                    )
                )
            files.append(dest / "Modes.csv")
            audit.write(files[-1], rows)
    rows = audit.audit(tmp_path, Path(__file__).resolve().parents[1])
    assert len(rows) == 20 and sum(r["basis"] == "layout" for r in rows) == 14
    assert all(r["first_90"] == 90 and r["at_96"] == 96.0 for r in rows)
    with files[0].open() as f:
        bad = list(csv.DictReader(f))
    bad[5]["Y_project_pct"] = "80"
    audit.write(files[0], bad)
    with pytest.raises(ValueError, match="Cumulative"):
        audit.audit(tmp_path, Path(__file__).resolve().parents[1])


def test_refined_free_edges_keep_interface_nodes_and_first_moments():
    from tools.kobe_recovery.core_patch import check, template, weights

    cells = template()
    w = check(cells)
    assert len(cells) == 160 and len(w) == 181
    assert {(x, y) for x in range(8, 17) for y in range(6, 13)} <= set(w)
    assert all(v > 0 for v in w.values())
    for x in [8, 16]:
        assert sorted(b for a, b in w if a == x) == [6 + j / 2 for j in range(13)]
    for x in [12]:
        assert sorted(b for a, b in w if a == x) == list(range(6, 13))
    for axis, centroid in enumerate([12, 9]):
        assert sum(p[axis] * v for p, v in w.items()) == pytest.approx(48 * centroid)
    for (x, y), v in w.items():
        assert w[24 - x, y] == pytest.approx(v)
    with pytest.raises(ValueError):
        check(cells[:-1])
    with pytest.raises(ValueError):
        weights(cells[0][::-1])


def test_edge_trial_uses_main_beam_and_rejects_overrides(tmp_path):
    from types import SimpleNamespace
    from tools.kobe_recovery.edge_beams import plan
    from tools.kobe_recovery.compare_edges import metrics

    cfg = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    cfg.write_text(json.dumps(dict(etabs_beam_weight_policy="GROSS_SECTION_LENGTH")))
    p = dict(
        section="Beam 600*800",
        A=0.48,
        E=33541020.0,
        G=13975425.0,
        J=0.0311,
        Iy=0.0256,
        Iz=0.0144,
        weight=24.992618,
    )
    frame = dict(category="BEAM", properties=p)
    case = SimpleNamespace(root=tmp_path, payload=dict(frames=[frame]))
    assert plan(case) == p
    case.payload["elastic_etabs_comparison"] = {"ULS": {"offsets": True}}
    with pytest.raises(ValueError):
        plan(case)
    case.payload.pop("elastic_etabs_comparison")
    frame["release_i"] = True
    with pytest.raises(ValueError):
        plan(case)
    rows = [dict(Y_pct=0.0) for _ in range(70)]
    rows[0]["Y_pct"] = 89.999999
    rows[65]["Y_pct"] = 0.01
    assert metrics(rows, "Y")["first90"] == 66
    assert metrics(rows, "Y")["at_40"] < 90
    rows[65]["Y_pct"] = float("nan")
    with pytest.raises(ValueError):
        metrics(rows, "Y")
