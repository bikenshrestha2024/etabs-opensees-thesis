"""[REF docs/source/tests/test_net550_screen.py.md]"""
from hashlib import sha256
import json

import pytest

from components.nbc105 import net550_screen as screen


def test_pull_changes_shear_as_well_as_bending():
    # 6 m bay, clear arms 2 m and 3 m. Gravity shear = 24 kN, moment = 25 kNm.
    row = dict(beam="a", brace_pull_gravity_kNm=25, brace_pull_kN=460, span_m=6,
               V_brace_pull_kN=300, brace_pull_use=.577, brace_pull_code_use=.865)
    assert screen._demand(row, (2, 3), .54, 1000) == pytest.approx((300, .577))
    assert screen._demand(row, (3, 2), .30, 1000) == pytest.approx((444, .865))
    with pytest.raises(ValueError):
        screen._demand(dict(row, V_brace_pull_kN=290), (2, 3), .54, 1000)


def test_zero_braces_is_not_a_zero_utilisation():
    empty = dict(braces=[], summary=dict(braces=dict(designed=0, not_satisfied=0)))
    assert screen._member_checks(empty)["braces"]["peak"] is None
    with pytest.raises(ValueError):
        screen._count([.9, float("nan")])


def test_tampered_member_forces_are_rejected(tmp_path):
    out = tmp_path / "02_RESULTS"
    inputs = tmp_path / "00_INPUT_SOURCE"
    out.mkdir()
    inputs.mkdir()
    files = []
    for name, lines in (("MRSM_case.csv", 34), ("MRSM_case.json", 1),
                        ("Native_Member_Component_Envelopes.csv", 17),
                        ("Native_Wall_Section_Actions.csv", 951), ("Linear_Combination_Source.json", 1)):
        b = b"a\n" * lines
        files.append(dict(path=str(out / name), sha256=sha256(b).hexdigest()))
        (out / name).write_bytes(b)
    (inputs / "GUI_ANALYSIS_OUTPUTS.json").write_text(json.dumps(files))
    (inputs / "CASE_MANIFEST.json").write_text("{}")
    assert screen._results(out, "MRSM_case", 8) == {}
    with pytest.raises(ValueError):
        screen._results(out, "MRSM_case", 9)
    (out / "Native_Member_Component_Envelopes.csv").write_bytes(b"b\n" * 17)
    with pytest.raises(ValueError):
        screen._results(out, "MRSM_case", 8)


def test_identical_model_receipts_are_separated_by_wall_concrete(tmp_path):
    base = tmp_path / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS/ULS_GRAVITY"
    def write_case(label, marker):
        p = base / label / "02_RESULTS/Linear_Combination_Source.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(dict(model_sha256="same", wall_concrete=marker)))
    write_case("original", None)
    write_case("corrected", screen.NET)
    assert screen._cases(tmp_path, False)["ULS_GRAVITY"][0].parents[1].name == "original"
    assert screen._cases(tmp_path, True)["ULS_GRAVITY"][0].parents[1].name == "corrected"
    write_case("duplicate", screen.NET)
    with pytest.raises(ValueError, match="Duplicate case"):
        screen._cases(tmp_path, True)
    assert len(screen._cases(tmp_path, False)) == 1


def test_archived_schedule_is_frozen_and_wrong_net_thickness_fails(tmp_path):
    gross = dict(thickness_mm=600, plate_mm=36, fck_MPa=45)
    def save_design(stamp, wall):
        p = tmp_path / "REINFORCEMENT_DESIGN" / stamp / "Reinforcement_Design.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(dict(walls=[wall] * 225)))
        return p
    archived = save_design(screen.GROSS_DESIGN, gross)
    assert screen._design(tmp_path, True) is None
    net = save_design("20261226_230000", dict(gross, net_mm=564))
    assert screen._design(tmp_path, True) == net
    save_design("20261226_230001", dict(gross, net_mm=572))
    assert screen._design(tmp_path, False) == archived
    assert screen._design(tmp_path, True) is None


def test_gravity_is_selected_from_the_combination_job_not_the_latest(tmp_path):
    cases = {str(i): (tmp_path / f"tag{i}/02_RESULTS/receipt.json", {}) for i in range(49)}
    jobs = tmp_path / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks"
    stages = ["GRAVITY", "COMBINATIONS_ULS", "COMBINATIONS_SLS", "RAYLEIGH_ULS", "RAYLEIGH_SLS"]
    for label in ("matching", "newest"):
        folder = jobs / label
        folder.mkdir(parents=True)
        status = [dict(key=k, status="DONE") for k in stages] + [dict(key="LOAD_PATH", status="FAILED")]
        (folder / "Status.json").write_text(json.dumps(dict(
            model_sha256="same", jobs=status, status="FINISHED WITH ERRORS")))
        prefix = "tag" if label == "matching" else "different"
        (folder / "COMBINATIONS_ULS.log").write_text(
            "".join(f"[ESM SAVED] same/{prefix}{i}\n" for i in range(49)))
        gravity = tmp_path / "02_GRAVITY" / label / "Direct_OpenSees_Gravity_Summary.json"
        gravity.parent.mkdir(parents=True)
        gravity.write_text("{}")
        (folder / "GRAVITY.log").write_text(label)
    selected, stages, gravity = screen._job(tmp_path, cases, "same")
    assert selected == gravity.parent.name == "matching"
    assert stages["LOAD_PATH"] == "FAILED"


@pytest.mark.parametrize("factor", [1.0, 1.02])
def test_saved_shear_allowance_preserves_torsion_and_rejects_mixed_tables(factor):
    def zone(v, f):
        face = [6, 20., 1]
        depth = screen.rc.effective_depth(1000., screen.rc.Face(*face), 41.)
        stress = (v*f + 1.6*80/.55) / (.55*depth)
        return dict(top=face, bottom=face, V_capacity_kN=v, V_analysis_kN=50.,
                    T_kNm=80., hoops=dict(stress_MPa=stress))
    rows = [zone(800., factor), zone(1000., factor)]
    assert screen._saved_shear_factor(rows) == factor
    for other in (2.02 - factor, 1.006):
        with pytest.raises(ValueError, match="shear allowance"):
            screen._saved_shear_factor(rows + [zone(950., other)])


@pytest.mark.parametrize("shear,torque,top,bottom,area", [
    (1595.184844872115, 22.954437094, (18,16.,2), (7,25.,1), 4056.434),
    (1382.777430769834, 12.318865187, (14,16.,2), (8,20.,1), 3418.274),
])
def test_reversal_checks_deeper_bar_layer_on_larger_face(shear, torque, top, bottom, area):
    top, bottom = map(lambda v: screen.rc.Face(*v), (top, bottom))
    kw = dict(width=550, depth=1000, edge=41, fck=45, fy=500, hinge=False,
              smallest_bar=16., tie_centre=31)
    select = screen.rc.select_beam_hoops
    one = select(shear, torque, tension=bottom, **kw)
    both = select(shear, torque, tension=bottom, opposite=top, **kw)
    assert both == select(shear, torque, tension=top, opposite=bottom, **kw)
    assert top.area > bottom.area
    assert both["needed_mm2_per_m"] == pytest.approx(area)
    assert one["provided_mm2_per_m"] < area < both["provided_mm2_per_m"]
    assert both["stress_MPa"] > one["stress_MPa"]
    assert both["use"] < 1 and not both["reason"]
    row = dict(top=[top.count, top.diameter, top.layers], bottom=[bottom.count, bottom.diameter, bottom.layers], V_capacity_kN=shear, V_analysis_kN=0.,
               T_kNm=torque, hoops=both)
    assert screen._saved_shear_factor([row]) == 1.
    with pytest.raises(ValueError, match="Mixed beam"):
        screen._saved_shear_factor([row, dict(row, hoops=one)])
