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
    monkeypatch.setattr(report.details, "FAMILIES", ("Beam",))

    class Histories:
        def group(self, name):
            return ["620"], ["KY_I", "slip_m"], np.ones((2, 1, 2))

    monkeypatch.setattr(report, "SavedHistories", lambda place: Histories())
    loop = dict(x=np.arange(2), y=np.arange(2), scale=1, xlabel="Curvature", ylabel="Moment", where="start zone")
    monkeypatch.setattr(report.member_loops, "read", lambda place, m, z, run: dict(loop) if z == "START" else None)
    (row,), made = report.recorded(None)
    assert row["schedule"] == made[row["run"], "Beam"][2]["schedule"] == schedule
    assert row["top"] == row["bottom"] == bars
    assert row["cylinder"] == 36 and row["fcc"] == pytest.approx(fcc)
    assert row["calculated"] == max(map(abs, report.details.section_loop(section["id"])["moment"]))
    monkeypatch.setattr(report, "installed", lambda *args: (schedule, dict(section, id="different"), core))
    with pytest.raises(ValueError, match="no matching"):
        report._frame_record(RUN, member, "START", schedule)
