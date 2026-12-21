"""Mirrored single-leg modal controls. [REF mirror_compare.py.md]"""

import pytest

from tools.kobe_recovery import mirror_compare as mc


def test_all_patterns_and_control():
    assert len(list(mc.cases())) == 12
    cases = list(mc.cases(True))
    assert len(cases) == len(set(cases)) == 13
    assert cases[-1] == ("M6", "Inverted")
    for model in ("M2", "M4", "M6"):
        assert {p for m, p in cases if m == model and p.startswith("Single")} == {
            "SingleXY",
            "SingleYX",
            "SingleIn",
            "SingleOut",
        }
    assert mc.coefficient("SingleIn") == 5200
    assert mc.coefficient("SingleIn", True) == 5471
    assert mc.coefficient("Inverted", True) == 2735.5
    with pytest.raises(ValueError):
        mc.coefficient("Inverted")


def test_bad_layout():
    with pytest.raises(ValueError):
        mc.coefficient("TwinIn")


def fake_rows():
    records = {(f"Event{i}", a) for i in range(8) for a in ("XY", "YX")}
    rows = []
    for factor in mc.s.SCALES:
        for event, axis in records:
            row = {
                "event": event,
                "axis": axis,
                "factor": factor,
                "cd": mc.s.CD * factor,
                "force": 2000,
                "speed": 0.2 if factor == 0.85 else 0.1,
                "stroke": 15,
                "drift": 1.02 * factor,
                "roof": 300,
                "base": 12345,
                "accel": 2,
                "balance_pct": 0.001,
                "refinement": 0.002,
                "work": 500,
            }
            rows.append(row)
    return rows, records


def test_limit_uses_fastest_piston_across_all_properties():
    rows, records = fake_rows()
    summary = mc.envelopes(rows, records, mc.s.CD)
    assert summary["bound_kN"] == pytest.approx(1.15 * mc.s.CD * 0.2**0.4)
    assert summary["drift_pct"] == 1.02
    assert summary["travel_mm"] == 25
    assert summary["reserve_kN"] == pytest.approx(1.15 * mc.s.CD * (1.3 * 0.2) ** 0.4)
    assert summary["eligible"] is False


@pytest.mark.parametrize(
    "issue", ["lost", "dup", "cd", "refinement", "balance_pct", "work", "force"]
)
def test_three_sweeps_are_complete_and_finite(issue):
    rows, records = fake_rows()
    if issue == "lost":
        rows.pop()
    elif issue == "dup":
        rows[-1] = rows[-2]
    else:
        rows[-1][issue] = float("nan") if issue in ("work", "force") else 123
    with pytest.raises(ValueError):
        mc.envelopes(rows, records, mc.s.CD)


def test_control_rejects_changed_mode_data():
    plan = {"links": [42], "model_sha256": "model", "workbook_sha256": "workbook"}
    control = {"periods": [1.0, 2.0], "axial": [-1.0, 0.1], "Inverted": [-2.0, 0.8]}
    baseline = {"periods": [1.0, 2.0], "axial": [-1.0, 0.1]}
    mc.check_control(control, plan, baseline, plan)
    with pytest.raises(ValueError, match="control"):
        mc.check_control(control, plan, {**baseline, "periods": [1.0, 2.001]}, plan)
    with pytest.raises(ValueError, match="control"):
        mc.check_control(control, plan, baseline, {**plan, "model_sha256": "changed"})


def test_report_keeps_axis_assignment_separate_from_shape(tmp_path, monkeypatch):
    rows, records = fake_rows()
    summary = mc.envelopes(rows, records, mc.s.CD)
    item = dict(
        model="M4",
        shape="SingleYX",
        count=10,
        cd=mc.s.CD,
        kobe_XY_pct=1.23,
        kobe_YX_pct=0.456,
        **summary,
    )
    monkeypatch.setattr(mc, "ROOT", tmp_path)
    monkeypatch.setattr(mc, "collect", lambda previous=False: [item])
    mc.publish()
    out = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Layouts.html#M4-SingleYX" in out and "X out · Y in" in out
    assert "1.2300</td><td>0.4560" in out
    assert all(f"Common/M4_SingleYX/Cases_{k}.csv" in out for k in mc.s.SCALES)
    assert "Over" in out
