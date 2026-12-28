"""Regression checks for the published wall and brace comparisons.
[REF docs/validation/CHS406.md]
"""

import json
from math import isclose, sqrt
from pathlib import Path
from types import SimpleNamespace

import pytest

from components.nbc105 import (
    chs406,
    chs406_compare,
    chs406_report,
    chs406_transfer,
    chs457_net,
)
from components.nbc105.p28_linear import rows, sha256_file

REPORT = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS406"


def test_net_replaces_concrete_exactly_once():
    card = chs457_net.wall_card(45)
    h = card["h_equiv_m"]
    e = card["E_equiv_kPa"] / (5e6 * sqrt(45))
    assert isclose(e * h, 0.572) and isclose(e * h**3, 0.6**3 - 0.028**3)
    s = {"wall_trial": card, "section_mm": [406.4, 19.05]}
    chs457_net.check_grade(s, 45, net45=True)
    with pytest.raises(ValueError):
        chs457_net.check_grade(s, 45)
    with pytest.raises(ValueError):
        chs457_net.check_grade(
            dict(s, wall_trial=chs457_net.wall_card()), 45, net45=True
        )


def test_steel_ratio_is_relative_to_rc_and_not_total():
    q = chs406_compare._ratios(8172.161840482081, 4198.221604168421)
    assert q["RC_on_600"] == pytest.approx(0.682254682)
    assert q["total_on_600"] == pytest.approx(1.03274411)
    assert q["total_on_572"] > q["total_on_600"]


def test_signed_transfer_rejects_wrong_sign():
    r = chs406_transfer._section(-12123.97779, -4245.48)
    assert r["need_kN"] == pytest.approx(704.7901, abs=0.001)
    assert r["min_gross_mm_with_plate_at_fixed_V"] > 635
    with pytest.raises(ValueError):
        chs406_transfer._section(-12123.97779, 4245.48)


def test_complete_published_cases():
    r = rows(REPORT / "Checks.csv")
    assert len({(row["layout"], row["action"]) for row in r}) == len(r) == 42
    assert sum(int(x["brace_pin_over"]) for x in r) == 4
    assert sum(int(x["gross_over"]) for x in r) == 3
    assert {x["layout"] for x in r if float(x["gross_shear"]) > 1} == {"M3"}
    assert {x["layout"] for x in r if float(x["brace_pin"] or 0) > 1} == {"M1"}
    for x in r:
        assert x["release"] == "OPEN"
    assert len(list(chs406_report._floor(lambda k: rows(REPORT / (k + ".csv"))))) == 25
    assert len(rows(REPORT / "Forces/Spectra.csv")) == 84
    assert len(rows(REPORT / "Forces/Initial.csv")) == 56
    assert len(rows(REPORT / "FVD/Devices.csv")) == 80


def test_matched_geometry_or_fail_closed(tmp_path):
    study = tmp_path / "CHS406_NET45"
    f = study / "REPORTS/ALL_LAYOUTS/Views"
    f.mkdir(parents=True)
    path = f / "M1.osmodel"
    path.write_bytes(b"assignment")
    trial = study / "Run/M1/Trial.json"
    trial.parent.mkdir(parents=True)
    trial.write_bytes(b"trial")
    case = SimpleNamespace(
        root=tmp_path / chs406.SOURCE / "M1", model_sha256="a", config_sha256="b"
    )
    manifest = {
        "study": study.name,
        "layouts": {
            "M1": {
                "source_sha256": "a",
                "config_sha256": "b",
                "net_card": chs457_net.wall_card(45),
                "trial_sha256": sha256_file(trial),
                "files": {path.name: sha256_file(path)},
            }
        },
    }
    (f / "Views.json").write_text(json.dumps(manifest), encoding="utf8")
    assert chs406_report.asset(case, "osmodel") == path
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        chs406_report.asset(case, "osmodel")
    case.config_sha256 = "stale"
    with pytest.raises(ValueError):
        chs406_report.asset(case, "views")


def test_m2_hosts_and_directional_periods():
    archive = rows(REPORT / "Comparison/Archive.csv")
    [m2] = [row for row in archive if row["layout"] == "M2"]
    assert (m2["braces_designed"], m2["damper_legs"]) == ("0", "20")
    assert chs406_report._brace_ratio(0, m2["braces_highest_use"]) == "N/A"
    assert float(m2["FVD_use"]) == pytest.approx(2937.78402 / 3000)
    assert m2["FVD_storey"] == "13"
    with pytest.raises(ValueError, match="missing CHS"):
        chs406_report._brace_ratio(20, "")
    periods = list(chs406_report._period_rows(archive))
    assert len(periods) == 14
    assert {r[-1] for r in periods if r[1] == "Y"} == {"Empirical cap"}
    assert {r[-1] for r in periods if r[1] == "X"} == {"Rayleigh"}
    for field in ("X_Aw_m2", "Y_adopted_s"):
        with pytest.raises(ValueError, match="archived wall"):
            list(chs406_report._period_rows([{**m2, field: "1.8"}]))
    for r in rows(REPORT / "Forces/Spectra.csv"):
        assert float(r["period_s"]) == pytest.approx(
            min(float(r["rayleigh_s"]), 1.25 * float(r["empirical_s"]))
        )
