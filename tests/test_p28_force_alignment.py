"""Regression checks for the common action audit. [REF docs/validation/P28_MOVE.md]"""

import numpy as np
import pytest

from components.nbc105 import p28_force_alignment as fa


def test_extreme_requires_governing_case_and_value():
    cards = [
        {
            "member": "1235",
            "P_min": -7,
            "P_max": 2,
            "P_min_case": "A",
            "P_max_case": "B",
        }
    ]
    values = {k: np.array([[x]]) for k, x in zip("ABC", (-7.0, 2.0, -7.0), strict=True)}

    def errors():
        return [r["over_1e_9"] for r in fa._extrema(cards, values, ("P",))]

    assert errors() == [0, 0]
    cards[0]["P_min_case"] = "C"
    assert errors() == [0, 0]
    cards[0]["P_min_case"] = "B"
    assert errors() == [1, 0]
    cards[0]["P_max"] = 3
    assert errors() == [1, 1]
    values["C"][0, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        errors()


def test_raw_rejects_swapped_station_or_scope(tmp_path):
    p = tmp_path / "raw.csv"
    fields = ("P", "Vy", "Vz", "T", "My", "Mz")
    p.write_text(
        "case,id,end,scope," + ",".join(fields) + "\nA,1235,I+,signed,-1,2,3,4,5,6\n",
        encoding="utf8",
    )
    assert fa._raw(p, [["1235", "I+"]], "A", fields, "signed").tolist() == [
        [-1, 2, 3, 4, 5, 6]
    ]
    for end, scope in (("J-", "signed"), ("I+", "CQC")):
        with pytest.raises(ValueError, match="wrong member"):
            fa._raw(p, [["1235", end]], "A", fields, scope)


def test_history_must_match_model_and_bars(monkeypatch, tmp_path):
    monkeypatch.setattr(fa, "NAMES", ("M0",))
    link = {
        "layout": "M0",
        "study": "R84",
        "model": "m",
        "model_sha256": "m",
        "design_sha256": "d",
        "orientation": "XY",
        "damping": ".05",
        "records": "8",
    }
    other = dict(link, design_sha256="older")
    evidence = {key: [link] for key in ("Layouts", "Materials", "Bars", "Runs")}
    evidence["Elastic"] = [other, link]
    monkeypatch.setattr(fa, "rows", lambda file: evidence[file.stem])
    assert fa.matched(tmp_path) == [link]
    evidence["Runs"] = [other]
    with pytest.raises(ValueError, match="history design"):
        fa.matched(tmp_path)
    evidence["Elastic"] = [other]
    with pytest.raises(ValueError, match="elastic batch"):
        fa.matched(tmp_path)


def test_limit_includes_pull_and_torsion():
    from components.nbc105.rc_section_design import STEEL_FACTOR, STIRRUP_FY_LIMIT

    beam = {
        "beam": 379,
        "zone": "MIDDLE",
        "width_mm": 500,
        "depth_mm": 1000,
        "segments": list(range(3300)),
        "V_analysis_kN": 500,
        "V_capacity_kN": 800,
        "V_brace_pull_kN": 900,
        "T_kNm": 15,
        "hoops": {
            "stress_MPa": 2,
            "concrete_MPa": 0.5,
            "stress_limit_MPa": 5,
            "provided_mm2_per_m": 2000,
        },
    }
    [r] = fa._changed_strengths("M1", {"columns": [], "beams": [beam]}, "card")
    assert r["depth_mm"] == 948 and r["old_depth_mm"] == pytest.approx(848)
    assert r["limit_kN"] == pytest.approx(
        (0.5 + 2 * STEEL_FACTOR * STIRRUP_FY_LIMIT / 500) * 500 * 948 / 1000
    )
    beam["segments"] = [0] * 3300
    with pytest.raises(ValueError, match="duplicate"):
        list(fa._changed_strengths("M1", {"columns": [], "beams": [beam]}, "card"))


def test_paired_combinations_require_each_member_group(tmp_path):
    import json

    groups = ["RC beams", "RC columns", "Shear wall piers", "Coupling beams"]
    diag = tmp_path / "COMBINATION_CHECK" / "sample"
    diag.mkdir(parents=True)
    receipt = diag / "Combination_Check.json"
    rows = []
    for (state, method), count in fa.STAGES.items():
        for number in range((count + 1) // 2):
            case = (
                "ULS_GRAVITY" if method == "Gravity" else f"{method}_{state}_{number}"
            )
            rows.extend(
                {
                    "case": case,
                    "state": state,
                    "group": group,
                    "checked": 1,
                    "passed": 1,
                    "highest_use": 0.7,
                }
                for group in groups
            )
    rec = {"layout": "M0", "model": "m", "design": "d", "design_sha256": "hash"}
    design = {k: [{}] for k in ("beams", "columns", "walls", "coupling_beams")}
    design.update(braces=[], combinations=list(range(49)))
    check = {"design": "d", "model_sha256": "m", "missing": [], "rows": rows}
    receipt.write_text(json.dumps(check), encoding="utf8")
    trace, flags = fa._common_checks(rec, design, tmp_path)
    assert len(trace) == 100 and not flags
    rows[1] = rows[0]
    receipt.write_text(json.dumps(check), encoding="utf8")
    with pytest.raises(ValueError, match="combination groups"):
        fa._common_checks(rec, design, tmp_path)


def test_kocaeli_whole_section_and_elastic_range():
    limits = fa._shortening(3.5674117498, 33.4341)
    assert limits["elastic_mm"] == pytest.approx(6.4250715, abs=0.0001)
    assert limits["allowance_mm"] == pytest.approx(16.634874, abs=0.001)
    assert limits["use"] == pytest.approx(1.624, abs=0.002)
    assert fa._shortening(3.5674117498, 5.0)["use"] == 0
