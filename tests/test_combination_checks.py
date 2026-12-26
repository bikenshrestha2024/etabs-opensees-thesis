"""Every saved NBC combination is checked against the final steel. [REF docs/source/components/nbc105/combination_checks.py.md]"""
import json

import numpy as np
import pytest

from components.nbc105 import combination_checks as checks
from components.nbc105.reinforcement_design import Actions, design_beams, design_braces, design_columns, design_coupling_beams, design_walls


def _case(quake=1.):
    """One storey with a beam, a column, a brace, a pier and a coupling beam under gravity and one earthquake pair."""
    def frame(name, kind, nodes, width, depth, length, basis, **properties):
        return dict(object=name, category=kind, nodes=nodes, start=0., end=length, length=length, physical_width_m=width, physical_depth_m=depth,
                    basis=basis, properties=dict(E=5000e3 * 45 ** .5, **properties))
    nodes = {"1": [0., 0., 0.], "2": [0., 0., 3.8], "3": [6., 0., 3.8], "4": [6., 0., 0.]}
    x, z = [[1., 0, 0], [0, 1., 0], [0, 0, 1.]], [[0, 0, 1.], [1., 0, 0], [0, 1., 0]]
    frames = [frame("C1", "COLUMN", [1, 2], 1.1, 1.1, 3.8, z), frame("C2", "COLUMN", [4, 3], 1.1, 1.1, 3.8, z),
              frame("B1", "BEAM", [2, 3], .48, 1., 6., x),
              frame("D1", "BRACE", [1, 3], .4, .4, 7.1, x, A=.0304, Iy=7.3e-4, Iz=7.3e-4, section="400*400*20 SHS")]
    payload = dict(nodes=nodes, frames=frames, shells=[], diaphragms=[dict(master_xyz=[3., 0., 3.8])])
    a = Actions.__new__(Actions)
    a.names, a.signed = ["ULS_GRAVITY", "MRSM_ULS_E_X_PM_PARALLEL_XEplus"], [True, False]
    a.frame_g, a.frame_e = np.zeros((2, 4, 2, 6)), np.zeros((2, 4, 2, 6))
    a.frame_g[:, :2, :, 0], a.frame_g[:, 2, :, 4], a.frame_g[:, 3, :, 0] = -9000., 300., -400.
    a.frame_e[1, :2, :, 4], a.frame_e[1, 2, :, 4], a.frame_e[1, 3, :, 0] = 1500. * quake, 400. * quake, 3000. * quake
    a.frame_e[1, 2, :, 2] = 200. * quake
    a.shear_gravity = np.zeros((4, 2, 6))
    wall = dict(length_m="2", thickness_m=".5", material="M45")
    a.walls = [dict(wall, kind="PIER", member="X6_Z0-2.3_X6-8", z_low_m="0", z_high_m="2.3"),
               dict(wall, kind="COUPLING_BEAM", member="X6_Z2.3_gap8-10", z_low_m="2.3", z_high_m="3.8")]
    a.wall_g, a.wall_e = np.zeros((2, 2, 2, 6)), np.zeros((2, 2, 2, 6))
    a.wall_g[:, 0, :, 0], a.wall_e[1, 0, :, 1], a.wall_e[1, 0, :, 4], a.wall_e[1, 1, :, 1] = -8000., 1800. * quake, 2500. * quake, 2000. * quake
    return payload, a, {i: i for i in range(4)}


def _design(payload, a, place):
    beams = design_beams(payload, a, place)
    return dict(beams=beams, columns=design_columns(payload, a, place, beams)[0], walls=design_walls(a),
                coupling_beams=design_coupling_beams(a), braces=design_braces(payload, a, place))


def test_the_worst_combination_gives_the_use_of_the_design():
    payload, a, place = _case()
    design = _design(payload, a, place)
    found = checks.member_uses(payload, design, a, place)
    for group, key in (("columns", "bending_use"), ("walls", "use"), ("coupling_beams", "use"), ("braces", "use")):
        rows, uses = found[group]
        assert uses.shape == (len(design[group]), 2) and rows == design[group]
        for row, use in zip(rows, uses):
            want = row[key]
            assert use.max() >= want * (1 - 1e-9) and use.max() <= max(want, row["use"]) * (1 + 1e-9)
    assert found["beams"][1].max(1) == pytest.approx([r["bending_use"] for r in design["beams"]], rel=1e-6, abs=.4)
    assert (found["braces"][1][:, 1] > found["braces"][1][:, 0]).all()           # the earthquake governs the brace


def test_a_combination_above_the_strength_is_a_fail_and_names_the_member():
    payload, a, place = _case()
    design = _design(payload, a, place)
    stronger = _case(quake=6.)[1]
    rows = checks.table(payload, design, stronger, place, state="ULS")
    brace = next(r for r in rows if r["group"] == "Steel braces" and r["case"].startswith("MRSM"))
    assert (brace["result"], brace["passed"], brace["checked"], brace["member"]) == ("FAIL", 0, 1, "D1")
    assert all(r["result"] == "PASS" for r in checks.table(payload, design, a, place, state="ULS"))
    assert brace["combination"] == "DL + 0.3 LL ± Ex" and brace["clause"] == "3.6.1"


def test_the_axial_force_counts_in_the_check_of_a_coupling_beam():
    """[REF NBC105-2025 Annex A 5.5(2), printed p. 79]"""
    payload, a, place = _case()
    design = _design(payload, a, place)
    a.wall_e[1, 1, :, 0] = 2500.
    rows = [r for r in checks.table(payload, design, a, place, state="ULS") if r["group"] == "Coupling beams"]
    assert [r["result"] for r in rows] == ["PASS", "FAIL"]                       # the bars were chosen without this force
    again = _design(payload, a, place)
    use = checks.member_uses(payload, again, a, place)["coupling_beams"][1]
    assert use.max() == pytest.approx(again["coupling_beams"][0]["use"]) and use.max() <= 1


def test_names_of_the_combinations_are_written_as_in_the_code():
    assert checks.describe("ULS_GRAVITY") == "1.2 DL + 1.5 LL"
    assert checks.describe("ESM_ULS_STABILITY_Y_PM_PARALLEL_YEminus") == "0.9 DL ± Ey"
    assert checks.describe("MRSM_SLS_E_X_PM_PARALLEL_XEplus") == "DL + 0.3 LL ± Ex"


def test_storeys_of_members_follow_the_floor_levels():
    levels = [3.8, 7.6, 11.4]
    assert [checks.storey("beams", z, levels) for z in (3.8, 7.6)] == [1, 2]
    assert [checks.storey("walls", z, levels) for z in (0., 2.3, 3.8, 6.1, 7.6)] == [1, 1, 2, 2, 3]


def test_the_design_takes_the_combinations_of_both_limit_states(tmp_path):
    """SLS forces can exceed ULS forces, because NBC 105:2025 §5.3.2.2 gives no ductility reduction at SLS."""
    from components.nbc105 import reinforcement_design as design

    def save(stage, state, name):
        folder = tmp_path / stage / "RUNS" / f"LINEAR_FOUNDATION_{state}" / name / "run" / "02_RESULTS"
        folder.mkdir(parents=True)
        (folder / f"{name}.json").write_text(json.dumps(dict(model_sha256="a")))
        (folder / "Native_Wall_Section_Actions.csv").write_text("")
    save("03_ESM", "ULS", "ULS_GRAVITY")
    for method, stage in (("ESM", "03_ESM"), ("MRSM", "05_MRSM")):
        save(stage, "ULS", f"{method}_ULS_E_X_POS_PARALLEL_XEplus")
    assert set(design.design_folders(tmp_path, "a")) == {"ULS_GRAVITY", "ESM_ULS_E_X_POS_PARALLEL_XEplus", "MRSM_ULS_E_X_POS_PARALLEL_XEplus"}
    save("05_MRSM", "SLS", "MRSM_SLS_E_X_POS_PARALLEL_XEplus")
    save("03_ESM", "SLS", "ESM_SLS_E_X_POS_PARALLEL_XEplus")
    assert len(design.design_folders(tmp_path, "a")) == 5
    assert set(design.design_folders(tmp_path, "a", include_esm=False)) == {
        "ULS_GRAVITY", "MRSM_ULS_E_X_POS_PARALLEL_XEplus", "MRSM_SLS_E_X_POS_PARALLEL_XEplus"}


def test_the_code_check_table_shows_the_combinations(tmp_path, monkeypatch):
    from components.nbc105 import case_check

    rows = [dict(state="ULS", case=c, group="RC beams", highest_use=u, member="B1", storey=1, combination="DL + 0.3 LL ± Ex", result=r)
            for c, u, r in (("ULS_GRAVITY", .5, "PASS"), ("MRSM_ULS", 1.2, "FAIL"))]
    monkeypatch.setattr(checks, "latest", lambda root, sha: dict(design="20261224_1", rows=rows, missing=["SLS: not saved"]))
    found = case_check.combination_rows(tmp_path, "a", "20261224_1")
    assert [(r["item"], r["value"], r["result"]) for r in found] == [
        ("Load combinations, ULS", "1 of 2 pass for every member", "FAIL"), ("Load combinations, SLS", "", "NOT RUN")]
    assert "1.20" in found[0]["note"]
    assert case_check.combination_rows(tmp_path, "a", "another design")[0]["result"] == "NOT RUN"


def test_the_code_check_table_shows_the_elastic_time_histories(tmp_path, monkeypatch):
    from components.linear_time_history import member_check
    from components.nbc105 import case_check

    rows = [dict(group="Shear wall piers", checked=225, passed=224, highest_use=1.12, member="X6", storey=2, over_in_a_record=3, result="FAIL"),
            dict(group="RC beams", checked=9, passed=9, highest_use=.7, member="B1", storey=4, over_in_a_record=0, result="PASS")]
    saved = dict(design="20261225_1", rows=rows, records=list("ABCDEFGH"), drift=dict(X=.005, Y=.03))
    monkeypatch.setattr(member_check, "latest", lambda root, sha: saved)
    found = case_check.elastic_history_rows(tmp_path, "a", "20261225_1")
    assert [(r["item"], r["value"], r["result"], r["clause"]) for r in found] == [
        ("Shear wall piers", "224 of 225 pass", "FAIL", "main code §8.1.3"), ("RC beams", "9 of 9 pass", "PASS", "main code §8.1.3"),
        ("Storey drift X", "0.500%", "PASS", "main code §5.5.3"), ("Storey drift Y", "3.000%", "FAIL", "main code §5.5.3")]
    assert "1.12" in found[0]["note"] and "mean of 8 records" in found[0]["note"]
    assert [r["result"] for r in case_check.elastic_history_rows(tmp_path, "a", "newer")] == ["NOT RUN"]
