"""Fixed-opening research model. Geometry, units and screening checks."""

from collections import Counter

import pytest

from components.model import p25_boundary as b
from components.nbc105 import p25_boundary_review as report
from components.nbc105 import p25_boundary_run as run
from components.nbc105 import p25_ribs as ribs


def test_grid():
    rows = b.members()
    assert len({r["tag"] for r in rows}) == len(rows) == 20 * 25 + 17 * 51 + 850
    webs = b.panels()
    assert len(webs) == 850
    for web in webs:
        x, _y, z = web["origin"]
        assert web["height"] in (1180, 1480)
        if web["axis"] == "X":
            assert web["width"] == 1250
            assert any(
                a <= x < x + 1250 <= c
                for a, c in [(6000, 8000), (10000, 14000), (16000, 18000)]
            )
        else:
            assert web["width"] == 1550
        assert z >= 510 and z + web["height"] <= 94490


def test_shared_intersections_single_mass():
    q = run.takeoff()
    assert len(q) == 225
    total = Counter()
    for x in q.values():
        total.update(x)
    assert total["BOX"] == pytest.approx(6 * 94910 * 65600 / 1e9)
    assert total["JAMB"] == pytest.approx(14 * 94910 * 36450 / 1e9)
    assert total["P25"] == pytest.approx(43.94825)
    assert sum(total.values()) == pytest.approx(201.769487527)
    assert sum(total.values()) * (run.p25.STEEL - 24.992618) == pytest.approx(
        10495.217854
    )
    with pytest.raises(ValueError):
        run.segment("X", 6000, 9500, 2)
    assert [report.widths(t) for t in (2000, 4000, 6000)] == [1250, 2500, 4650]


def test_ribs():
    assert ribs.section(90, 14) == pytest.approx((26416, 522059045.33333))
    with pytest.raises(ValueError):
        ribs.section(90, 12)
    assert ribs.strengths(90, 14, 4.841487374764079, 7000, 1000)[
        "E3_phi_Pn_kN"
    ] == pytest.approx(7520.51, abs=0.02)
    for row in ribs.classification():
        if row["detail"] == "uncredited face":
            assert row["MD_use"] > 1
        if row["detail"] == "outstand proxy 90":
            assert row["HD_use"] < 1
        if row["detail"] == "outstand proxy 100":
            assert row["HD_use"] > 1


def test_stud_slip_in_child():
    import subprocess
    import sys

    pytest.importorskip("openseespy")
    subprocess.run(
        [
            sys.executable,
            "-c",
            """from components.nbc105.p25_slip import coupon
for r in (1,2):
 a=coupon(1250,1180,100,r)
 assert abs(a["base_kN"]-7115.625)<1e-4
 assert a["steel_shear_use"]>1.3 and a["release"]=="OPEN"
 assert a["studs"]==200 and a["peak_to_mean"]>2
""",
        ],
        check=True,
    )


def test_stale_report(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace

    monkeypatch.setattr(report, "reports_root", lambda _: tmp_path)
    case = SimpleNamespace(root=tmp_path / "M2", model_sha256="a", config_sha256="b")
    folder = tmp_path / report.TOGETHER / "Boundary25"
    assert report.page(case) is None
    targets = {
        "index.html",
        "Layouts.csv",
        "review/Snapshot.json",
        "IFC/index.html",
        "IFC/Rise_contacts.csv",
        "IFC/Rise.ifc",
        "Restraint/Slip.csv",
        "Joints/Shear.csv",
    }
    for key in targets:
        path = folder / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")
    evidence = {
        "cases": {"M2": ["a", "b"]},
        "files": {k: report.sha256_file(folder / k) for k in targets},
    }
    (folder / "Evidence.json").write_text(json.dumps(evidence))
    assert report.page(case) == folder / "index.html"
    case.model_sha256 = "c"
    assert report.page(case) is None
    case.model_sha256 = "a"
    (folder / "Joints/Shear.csv").write_bytes(b"changed")
    assert report.page(case) is None


def test_no_cross_use_as_p25():
    from components.nbc105.p25_sensitivity import identity

    spec = {"model": "m", "boundary_trial": run.LABEL}
    case = {
        "layout": "M2",
        "stage": "all",
        "model_sha256": "m",
        "inputs": {"boundary_trial": run.LABEL},
    }
    with pytest.raises(ValueError, match="wrong trial"):
        identity("M2", "25", spec, case)


def test_cancellable_jobs(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace

    from components.validation import report_folder

    monkeypatch.setattr(report_folder, "reports_root", lambda _: tmp_path)
    monkeypatch.setattr(run, "native_exe", lambda: Path(__file__))
    monkeypatch.setattr(
        run.p25, "load_case", lambda _: SimpleNamespace(can_launch_analyses=True)
    )
    monkeypatch.setattr(run.p25, "verified_script", lambda _: True)
    out, jobs = run.queue_plan(tmp_path)
    assert out.is_dir() and out.name.startswith("Boundary25_")
    assert len(jobs) == 30 and len({j[0] for j in jobs}) == 30
    for i in range(7):
        assert [x[-1] for _, x in jobs[4 * i : 4 * i + 4]] == [
            f"M{i}",
            f"M{i}",
            "ULS",
            "SLS",
        ]
    assert jobs[-1][1][-1] == "--finish"
    assert all("nltha" not in args[1].lower() for _, args in jobs)


def test_diagonal_shifts_are_physical_and_isolated():
    import math

    from components.nbc105 import r90_plate_detail as d

    assert d.cage(False)["angle_deg"] == 19
    assert d.roof_split()["angle_deg"] == 8.25
    for step in (-2, 0, 2):
        lower = d.cage(False, rise_mm=694 + step)
        upper = d.roof_split(rise_mm=294 + step)
        for c, h, bars in [(lower, 694 + step, 14), (upper, 294 + step, 24)]:
            assert math.isclose(math.tan(math.radians(c["angle_deg"])) * 2000, h)
            assert c["diagonal_count"] == bars and c["face_reserve_mm"] > 0
            assert c["seat_reserve_mm"] > 0
        assert upper["roof_reserve_mm"] > 0


def test_plated_models_have_their_own_profile():
    from types import SimpleNamespace

    from components.nonlinear_time_history.wall_steel_plates import require_no_plate
    from components.ui.element_sizes import embedded_plate

    shell = {"properties": {}}
    case = SimpleNamespace(payload={"shells": [shell, {"properties": {}}]})
    assert not embedded_plate(case)
    require_no_plate(case.payload)
    for mm in (25, 28):
        shell["properties"]["steel_plate_m"] = mm / 1000
        assert embedded_plate(case) == str(mm)
        with pytest.raises(ValueError, match="already has a steel plate"):
            require_no_plate(case.payload)
