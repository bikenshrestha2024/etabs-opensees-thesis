"""Fast checks plus optional read-only validation on the Direct pair."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_register_frame as frame


def test_reject_other_trials():
    step = {
        "dt_s": 0.01,
        "tolerance": 1e-7,
        "max_iterations": 24,
        "max_depth": 7,
        "algorithm": "Newton",
        "test": "NormDispIncr",
    }
    frame._trial(step)
    for edit in (
        {"tolerance": 1e-5},
        {"full_step_max_iterations": 8},
        {"max_iterations": 8},
    ):
        with pytest.raises(ValueError):
            frame._trial(step | edit)


def test_series_spring_and_mismatch():
    # N/mm and kN/m have the same numerical value.
    frame._series(10_000, 1_000, 10, 500)
    with pytest.raises(ValueError):
        frame._series(10_000, 1_000, 10, 1_000)


def test_bibliography_and_limits():
    sources = frame._references()
    assert len({r["id"] for r in sources}) == len(sources)
    for r in sources:
        assert r["url"].startswith(("https://",)) or not r["url"]
        assert r["locator"] and r["use"]
        assert r["doi"] == "—" or r["doi"].startswith("10.")
        assert all(isinstance(x, str) for x in r.values())


def test_confinement_crosscheck():
    q = {
        "width_mm": 500,
        "depth_mm": 600,
        "cover_mm": 35,
        "tie_diameter_mm": 10,
        "bar_diameter_mm": 20,
        "bars_along_y": 4,
        "bars_along_z": 3,
        "cover_fc_mpa": 30,
        "cover_epsc0": -0.002,
    }
    detail = {"hoop_spacing_mm": 100, "horizontal_legs": 3, "vertical_legs": 4}
    record = {
        "detailing": detail,
        "assumed_hoop_yield_mpa": 500,
        "assumed_hoop_ultimate_strain": 0.06,
        "ecu_coefficient": 0.6,
        "mander": {"eps_cu_by_coefficient": {"0.6": 0}},
    }
    result, *_ = frame._calculate(q, record)
    assert result["bar_count"] == 10
    assert result["core_width_centreline_mm"] == 420
    assert result["rho_x"] != result["rho_y"]
    record["mander"] = result
    q.update(
        core_fcc_mpa=result["fcc_mpa"],
        core_epsc0=-result["eps_cc"],
        core_epsU=-result["eps_cu_by_coefficient"]["0.6"],
    )
    frame._verify(q, record)
    q["core_epsU"] *= -1
    with pytest.raises(ValueError):
        frame._verify(q, record)


@pytest.mark.skipif(
    not os.getenv("M6_REGISTER_DIRECT"), reason="Private Direct pair optional"
)
def test_direct_pair():
    rows, sources = frame.catalog(Path(os.environ["M6_REGISTER_DIRECT"]))
    assert len(rows) == len({x["id"] for x in rows})
    assert {r["id"] for r in sources} == {ref for x in rows for ref in x["refs"]}
    assert all(
        set(x)
        == {
            "id",
            "group",
            "model",
            "parameter",
            "value",
            "unit",
            "status",
            "sensitivity",
            "basis",
            "impact",
            "source",
            "refs",
        }
        for x in rows
    )
    assert all(
        isinstance(y, str)
        for x in rows
        for key, y in x.items()
        if key not in ("value", "refs")
    )
    assert sum(x["parameter"] == "core_fcc_mpa" and x["value"] < 0 for x in rows) == 3
    assert sum(x["parameter"] == "Cd" for x in rows) == 4
    assert any(x["status"] == "Missing" for x in rows)
    assert all(":" not in x["source"][:2] for x in rows)
    json.dumps(rows, allow_nan=False)
