"""Verify Office curve selection using saved sections only. [REF docs/validation/20261231_MEMBER_DETAILS/README.md]"""

import importlib
from pathlib import Path

import numpy as np
import pytest

report = importlib.import_module("docs.validation.20261231_MEMBER_DETAILS.report_details")
RUN = dict(root=Path("saved"), layout="M0", event="Chi-Chi", orientation="YX", part=1, state="DONE")


def test_unverified_or_incomplete_schedule_stops_export(monkeypatch):
    monkeypatch.setattr(report.run_queue, "bars", lambda root, run: "unverified")
    with pytest.raises(ValueError, match="no verified"):
        report._run_inputs(RUN)
    monkeypatch.setattr(report.run_queue, "bars", lambda root, run: "latest")
    with pytest.raises(ValueError, match="no verified"):
        report._run_inputs(dict(RUN, state="WAITING"))


def test_changed_zone_and_missing_curve_are_counted_separately(monkeypatch):
    monkeypatch.setattr(report.run_queue, "bars", lambda root, run: "earlier")
    monkeypatch.setattr(report.run_queue, "_selection", lambda root, run: (root, {"config": {"expected_reinforcement_sha256": "saved"}}, "earlier"))
    frame = [dict(kind="BEAM", member=str(i), zone="START", matched_id=v) for i, v in enumerate(("A", "B", "C"))]
    monkeypatch.setattr(report, "_read", lambda path, digest: {"frame_map": frame})
    monkeypatch.setattr(report, "_baseline", lambda schedule: {("BEAM", str(i), "START"): "A" for i in range(3)})
    monkeypatch.setattr(report.details, "curves", lambda: dict(sections={"A", "B", "C"}, loops={"A", "B"}))
    _, coverage = report._run_inputs(RUN)
    assert (coverage["zones"], coverage["changed"], coverage["missing"]) == (3, 2, 1)
    frame.append(frame[0])
    with pytest.raises(ValueError, match="duplicated"):
        report._run_inputs(RUN)


@pytest.mark.parametrize("schedule, bars, fcc", [("earlier", "2Ø36", 46.718746), ("latest", "5Ø25", 46.541445)])
def test_recorded_and_plotted_loops_follow_verified_620_start(monkeypatch, schedule, bars, fcc):
    member = next(m for m in report.details.members("M0", "Beam", 1) if m["member"] == "620")
    section = report.details.running_section(member) if schedule == "earlier" else report.details.sections()[member["start"]]
    law = report.details.curves()["sections"][section["id"]]
    core = dict(fck_MPa=45, fco_MPa=36, fcc_MPa=law["fcc"], eps_cc=law["ecc"], eps_cu=law["ecu"])
    monkeypatch.setattr(report, "installed", lambda *args: (schedule, section, core))
    monkeypatch.setattr(report, "finished", lambda outputs: [RUN])
    monkeypatch.setattr(report, "_run_inputs", lambda run: (run["root"], dict(schedule=schedule)))
    loop = dict(x=np.arange(2), y=np.arange(2), scale=1, xlabel="Curvature", ylabel="Moment", where="start zone",
                axis="Y", source="Member_History.f32", samples=2)
    monkeypatch.setattr(report, "measured", lambda *args: ([], {"Beam": (member, "START", loop)}, []))
    (row,), made = report.recorded(None)
    assert row["schedule"] == made[row["run"], "Beam"][2]["schedule"] == schedule
    assert row["top"] == row["bottom"] == bars
    assert row["cylinder"] == 36 and row["fcc"] == pytest.approx(fcc)
    assert row["calculated"] == max(map(abs, report.details.section_loop(section["id"])["moment"]))
    monkeypatch.setattr(report, "installed", lambda *args: (schedule, dict(section, id="different"), core))
    with pytest.raises(ValueError, match="no matching"):
        report._frame_record(RUN, member, "START", schedule)


def test_original_four_leg_zone_keeps_its_trace_without_a_six_leg_benchmark(monkeypatch):
    """S13 beam 259 START was built with a different cage in the original T3 intervals."""
    member = next(m for m in report.details.members("M0", "Beam", 13) if m["member"] == "259")
    earlier = report.details.running_section(member)
    assert earlier["legs_y"] == 6
    section = dict(earlier, id="d5096b2c98c64736", legs_y=4)
    core = dict(fck_MPa=45, fco_MPa=36, fcc_MPa=57.7088442673, eps_cc=.0080302345, eps_cu=.0103034290)
    verified = {("BEAM", "259", "START"): section["id"]}
    monkeypatch.setattr(report, "installed", lambda *args: ("earlier", section, core))
    monkeypatch.setattr(report, "finished", lambda outputs: [RUN])
    monkeypatch.setattr(report, "_run_inputs", lambda run: (run["root"], dict(schedule="earlier", _frame_ids=verified)))
    loop = dict(x=np.array([-.002, .001]), y=np.array([-416., 242.]), scale=1e3,
                xlabel="Local Y curvature (1/km)", ylabel="Moment (kN·m)", where="start zone, I, local Y",
                axis="Y", source="Member_History.f32", samples=2, run="Original T3")
    monkeypatch.setattr(report, "measured", lambda *args: ([], {"Beam": (member, "START", loop)}, []))
    monkeypatch.setattr(report.drawings, "calculated", lambda *args, **kw: pytest.fail("No substitute benchmark"))
    coverage = []
    (row,), made = report.recorded(None, coverage)
    assert coverage == [{"schedule": "earlier"}]
    assert row["section"] == section["id"] and row["legs_y"] == 4 and row["fcc"] == core["fcc_MPa"]
    assert (row["x_low"], row["x_high"], row["y_low"], row["y_high"]) == (-2., 1., -416., 242.)
    assert row["calculated"] is None and "benchmark unavailable" in row["where"]
    m, zone, trace = made[row["run"], "Beam"]
    from matplotlib.figure import Figure
    ax = Figure().subplots()
    report.drawings._hysteresis(ax, m, zone, trace)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert len(labels) == 1 and "benchmark unavailable" in labels[0]
    verified["BEAM", "259", "START"] = earlier["id"]
    with pytest.raises(ValueError, match="no matching"):
        report.recorded(None)


def test_clock_rejects_shift_and_duplicate():
    t = np.arange(4.)
    with pytest.raises(ValueError, match="mismatch"):
        report.verify_curves.clock(t + .001, t, "force")
    with pytest.raises(ValueError, match="Bad clock"):
        report.verify_curves.clock(t, np.array([0., 1., 1., 2.]), "samples")


def test_export_requires_local_history(tmp_path):
    with pytest.raises(ValueError, match="Missing local"):
        report.measured(RUN, tmp_path, {})


def test_maxwell_terminal_movement_is_signed_and_includes_spring():
    time = np.arange(3.)
    force = np.array([0., -5200., 0.])
    travel = np.array([0., -.5, -1.]) + force / 362478.46104403114
    metrics = report.verify_curves.maxwell(time, travel, force, np.zeros(3))
    assert metrics["error_mm"] < 1e-9 and metrics["work_kJ"] == pytest.approx(2600)
    assert metrics["inferred_speed"] == 1 and metrics["piston_mm"] == 1000


def test_only_comparable_curves_are_overlaid(monkeypatch):
    monkeypatch.setattr(report, "finished", lambda _: [RUN])
    monkeypatch.setattr(report, "_run_inputs", lambda _: (RUN["root"], {"schedule": "latest"}))
    monkeypatch.setattr(report, "_frame_record", lambda *args: {"section": "verified"})
    loop = dict(x=np.arange(2), y=np.arange(2), scale=1., xlabel="Strain", ylabel="Wall end, concrete and bars (MPa)",
                axis="Z", where="end", source="Member_History.f32", samples=2)
    chosen = {kind: (dict(member="1", storey=1), "START", dict(loop)) for kind in ("Column", "Shear wall")}
    monkeypatch.setattr(report, "measured", lambda *args: ([], chosen, []))
    rows, _ = report.recorded(None)
    assert len(rows) == 2 and all(row["calculated"] is None for row in rows)
    assert rows[1]["force"].endswith("(MPa)")


def test_all_calculated_laws_and_cutoffs():
    c = report.details.curves()
    assert len(report.verify_curves.references(c)) == 2*len(c["laws"]) + len(c["loops"]) + 4
    sections = dict(c["sections"])
    key = next(iter(sections))
    sections[key] = dict(sections[key], ecu=sections[key]["ecc"])
    with pytest.raises(ValueError, match="Core peak or limit"):
        report.verify_curves.references(dict(c, sections=sections))


def test_summary_requires_same_record_and_signed_peaks(monkeypatch):
    from components.ui import size_results

    run = dict(RUN, name="job")
    monkeypatch.setattr(report, "finished", lambda _: [run])
    row = dict(run="job", layout="M0", event="Chi-Chi", direction="YX", part="1", bars="new",
               top_X_mm="1", top_Y_mm="2", base_shear_X_kN="4", base_shear_Y_kN="5")
    data = dict(Response=[row], Checks=[])
    monkeypatch.setattr(size_results, "read", lambda _: data)
    coverage = [dict(run=report.label(run), schedule="latest", X_roof=-1., Y_roof=2., X_shear=-4.4, Y_shear=5.)]
    report.compare_summary(Path("saved"), coverage)
    assert coverage[0]["crosscheck"] == "Matched"
    row["top_X_mm"] = "1.1"
    with pytest.raises(ValueError, match="peak mismatch"):
        report.compare_summary(Path("saved"), coverage)
    row["direction"] = "XY"
    with pytest.raises(ValueError, match="identity mismatch"):
        report.compare_summary(Path("saved"), coverage)


def test_a_run_without_one_split_step_counts_as_zero():
    """M5 Hector Mine YX part 2 needed 2,000 attempts for 2,000 steps. The solver writes the count of splits only from the first split on."""
    curves = report.verify_curves
    assert curves.retries({"attempts": 2000, "accepted_steps": 2000}) == dict(retries=0, bisections=0)
    assert curves.retries({"attempts": 2006, "accepted_steps": 2003, "bisections": 3}) == dict(retries=3, bisections=3)
