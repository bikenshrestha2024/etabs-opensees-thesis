"""Section-level regressions. These tests never run a history or touch a saved design."""

import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from components.nonlinear_time_history import depth650_sections as sections


def _beam():
    return {
        "width_mm": 800,
        "depth_mm": 1050,
        "fck_MPa": 45,
        "longitudinal_fy_MPa": 550,
        "top": [5, 36, 2],
        "top_outer": 3,
        "top_extra_mm": 58,
        "top_effective_mm": 1050 - 59 - 2 * 130 / 5,
        "bottom": [4, 40, 1],
        "bottom_outer": 4,
        "bottom_extra_mm": 0,
        "bottom_effective_mm": 1050 - 61,
        "side": [3, 16],
        "inward_mm": 0,
        "hoops": {"hoop_mm": 12, "legs": 6, "spacing_mm": 75},
    }


def test_split_layers_keep_count_centroid_area_and_hoops():
    row = _beam()
    frame = sections._beam(row, 25)
    bars = frame[4]
    assert len(bars) == 15 and frame[6:] == (12, 75, 36, 6, 5)
    assert sum(a for x, y, a in bars) == pytest.approx(math.pi / 4 * (5 * 36**2 + 4 * 40**2 + 6 * 16**2))
    assert sum(y for x, y, a in bars[:5]) / 5 == pytest.approx(row["top_effective_mm"] - 525)
    row["top_effective_mm"] += 1
    with pytest.raises(ValueError, match="centroid"):
        sections._beam(row, 25)


def test_column_exact_areas_and_tie_size():
    points = [[x, y, 36] for x in (-576, 576) for y in (-576, 576)]
    steel = math.pi * 36**2
    row = {
        "size_mm": 1300,
        "fck_MPa": 45,
        "longitudinal_fy_MPa": 550,
        "bars": 4,
        "n36": 4,
        "n40": 0,
        "largest_bar_mm": 36,
        "hoops": {"hoop_mm": 12, "spacing_mm": 75, "legs": 2},
        "bars_per_side": 2,
        "steel_mm2": steel,
        "steel_ratio": steel / 1300**2,
        "section_bar_centres_mm": points,
    }
    assert sections._column(row, 40)[6:] == (12, 75, 36, 2, 2)
    row["steel_mm2"] -= 1
    with pytest.raises(ValueError, match="Column area"):
        sections._column(row, 40)


def test_reject_stale_hoops_or_incomplete_chs():
    with pytest.raises(ValueError, match="Link schedule"):
        sections._assign_links([_beam()], [])
    case = SimpleNamespace(payload={"frames": [{"object": "p", "category": "BRACE"}]})
    assert sections._braces(case, {"p"}, []) == []
    with pytest.raises(ValueError, match="CHS inventory"):
        sections._braces(case, set(), [])


def test_header_selection_by_id_restores_grade_after_failure(monkeypatch):
    old = (sections.dr.beam_section, sections.dr.column_section, sections.design.FY)
    case = SimpleNamespace(model_sha256="m", config_sha256="c", payload={})
    detail = {"model_sha256": "m", "config_sha256": "c", "steel_fy_MPa": 550, "approved": False}
    headers = {
        "a": {"diagonal_angle_deg": 27.1, "diagonal_provided_mm2": 1234},
        "b": {"diagonal_angle_deg": 9.6, "diagonal_provided_mm2": 1000},
    }
    monkeypatch.setattr(sections, "_headers", lambda p, d: headers)

    def plan(payload, basis, with_demand):
        if not with_demand:
            return "elastic"
        angle = float(os.environ["OPENSEES_LINTEL_ALPHA_DEG"])
        fy = float(os.environ["OPENSEES_LINTEL_FY_MPA"])
        return {
            k: {
                "alpha_deg": angle,
                "fy_mpa": fy,
                "vn_kN": 2 * fy / 1000 * q["diagonal_provided_mm2"] * math.sin(math.radians(angle)),
            }
            for k, q in headers.items()
        }

    monkeypatch.setattr(sections.lintel, "lintel_beam_hinge_plan", plan)
    monkeypatch.delenv("OPENSEES_LINTEL_FY_MPA", raising=False)
    monkeypatch.setenv("OPENSEES_LINTEL_ALPHA_DEG", "33")
    with pytest.raises(ValueError, match="Wrong detail"), sections.exact_sections(
        case, dict(detail, config_sha256="other")
    ):
        pytest.fail()
    with pytest.raises(RuntimeError, match="already active"), sections.exact_sections(case, detail):
        assert sections.design.FY == 550 and sections.dr.beam_section is sections._beam
        hook = sections.lintel.lintel_beam_hinge_plan
        assert hook({}, "TBI", False) == "elastic"
        result = hook({}, "TBI")
        assert [result[k]["alpha_deg"] for k in ("a", "b")] == [27.1, 9.6]
        with sections.exact_sections(case, detail):
            pytest.fail()
    assert (sections.dr.beam_section, sections.dr.column_section, sections.design.FY) == old
    assert sections.lintel.lintel_beam_hinge_plan is plan
    assert os.environ["OPENSEES_LINTEL_ALPHA_DEG"] == "33" and "OPENSEES_LINTEL_FY_MPA" not in os.environ


@pytest.mark.skipif(
    not os.environ.get("DEPTH650_TEST_STUDY"), reason="Set DEPTH650_TEST_STUDY for the seven local case receipts"
)
@pytest.mark.parametrize(
    "name,braces", list(zip(["M0", "M1", "M2", "M3", "M4", "M5", "M6"], [0, 20, 0, 56, 36, 112, 72], strict=True))
)
def test_released_layout(name, braces):
    from components.nonlinear_time_history import damped_outrigger as driver
    from components.ui.opensees_studio_case import load_case

    root = Path(os.environ["DEPTH650_TEST_STUDY"])
    case = load_case(root / "Cases" / name)
    detail = sections.build_design(case, root)
    assert detail == json.loads(json.dumps(detail, allow_nan=False))
    assert driver._depth650_boundaries(case, case.payload, detail)
    assert len(detail["braces"]) == braces and detail["approved"] is False
    assert len(detail["combinations"]) == 49
    original = sections._rows(root / "Frame/Nominal/DirectPull/EnvelopeLinks.csv")
    links = {(r["beam"], r["zone"]): (float(r["tie_mm"]), float(r["pitch_mm"]), int(r["legs"])) for r in original}
    with sections.exact_sections(case, detail):
        for r in detail["beams"]:
            v = sections.dr.beam_section(r, 25.0)
            assert (v[6], v[7], v[9]) == links[r["beam"], r["zone"]]
        for r in detail["columns"]:
            v = sections.dr.column_section(r, 40.0)
            assert sum(b[2] for b in v[4]) == pytest.approx(r["steel_mm2"])
        strength = sorted((root / "Smoke").glob(f"RC{name}_*/Coupling_Beam_Strength.json"))
        if strength:
            from components.nonlinear_time_history import wall_coupling_checks

            hinges = wall_coupling_checks.hinge_plan(case.payload, driver.HINGE_BASIS, strength[-1], case.root, "ULS")
            assert len(hinges) == 100
