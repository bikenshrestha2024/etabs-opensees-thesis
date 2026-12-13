"""Pier demand screening: section from a synthetic C-shaped wall and the boundary stress bounds.

[REF docs/source/tools/pier_demand_from_etabs.py.md]
"""
import json, sys, tempfile, unittest
import pytest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import pier_demand_from_etabs as m


def model(path):
    nodes, shells, n = {}, [], [0]

    def node(x, y, z):
        n[0] += 1; nodes[str(n[0])] = [x, y, z]; return n[0]
    # one straight wall panel 4 m long along x at y = 0, 3 m high, 0.5 m thick
    a, b, c, d = node(0, 0, 0), node(4, 0, 0), node(4, 0, 3), node(0, 0, 3)
    shells.append(dict(object="1", category="SHEAR WALL", nodes=[a, b, c, d], properties=dict(thickness=0.5), area=12.0))
    path.write_text(json.dumps(dict(nodes=nodes, shells=shells)), encoding="utf-8")


class T(unittest.TestCase):
    def test_section_and_stress(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "m.json"; model(p)
            sec = m.pier_sections(p, set())
            s = sec["P1"]
            self.assertAlmostEqual(s["area_m2"], 2.0)
            self.assertAlmostEqual(s["iy_m4"], 0.5 * 4 ** 3 / 12, places=6)   # about the y axis (along-wall length 4 m)
            env = {("Story1", "P1"): dict(p_comp=2000.0, v2=0, v3=0, m2=0, m3=0, case="x")}
            r = m.boundary_check(env, sec, fck_mpa=40.0)[0]
            self.assertAlmostEqual(r["axial_only_mpa"], 1.0, places=6)
            self.assertIsNone(r["boundary_required"])
            env2 = {("Story1", "P1"): dict(p_comp=2000.0, v2=0, v3=0, m2=0, m3=1.0e5, case="x")}
            r2 = m.boundary_check(env2, sec, fck_mpa=40.0)[0]
            self.assertGreater(r2["sigma_upper_mpa"], r2["sigma_lower_mpa"])


if __name__ == "__main__":
    unittest.main()


def test_separate_maxima_are_not_one_load_case(tmp_path):
    import openpyxl
    book=openpyxl.Workbook()
    sheet=book.active
    sheet.title="Pier Forces"
    sheet.append(["TABLE: Pier Forces"])
    sheet.append(["Story","Pier","Output Case","Case Type","P","V2","V3","M2","M3","Location"])
    sheet.append(["","","","","kN","kN","kN","kN-m","kN-m",""])
    sheet.append(["Story1","P1","A","Combination",-12000,0,0,0,0,"Bottom"])
    sheet.append(["Story1","P1","B","Combination",0,0,0,0,6000,"Top"])
    file=tmp_path/"forces.xlsx"
    book.save(file)
    source=tmp_path/"model.json"
    model(source)
    row=m.boundary_check(m.read_envelope(file),m.pier_sections(source,set()),fck_mpa=40)[0]
    assert row["sigma_lower_mpa"] > 8
    assert row["boundary_required"] is None
    assert row["axial_alone_exceeds"] is False
    assert row["concurrent_case_screen"] is None
    cases=m.read_envelope(file, concurrent_cases=["A","B"])
    result=m.boundary_check(cases,m.pier_sections(source,set()),fck_mpa=40)[0]
    check=result["concurrent_case_screen"]
    # M3 about the weak X axis governs the first assignment. Swapping axes
    # makes the axial case govern. No P from A is added to M3 from B.
    assert check["axis_1_peak_mpa"] == 36
    assert check["axis_2_peak_mpa"] == 6
    assert check["axis_1_case"] == "B" and check["axis_2_case"] == "A"
    assert result["boundary_required"] is None
    sheet["E3"]="N"
    book.save(file)
    with pytest.raises(ValueError,match="units"):
        m.read_envelope(file)


def test_archived_case_does_not_certify_stress():
    r=json.loads((ROOT / 'engineering/model_candidates/pier_demand_etabs_storey13_case.json').read_bytes())
    assert r['input_identity']['outrigger_storeys']==[13]
    assert len(r['rows'])==75
    assert all(v['boundary_required'] is None for v in r['rows'])
    assert sum(v['axial_alone_exceeds'] for v in r['rows'])==3


def test_signed_force_check_detects_repeated_axis_and_preserves_steps():
    from components.validation.etabs_wall_combinations import check_combinations
    rows = [["TABLE"], ["Story","Pier","Output Case","Case Type","Step Type","Step Number","Location",
                        "P","V2","V3","T","M2","M3"], [""]*7+["kN"]*3+["kN-m"]*3]

    def add(name, step, num, force, kind="LinStatic"):
        rows.append(["Story1","P1",name,kind,step,num,"Bottom",force,0,0,0,0,0])

    add("Dead",None,None,-100)
    add("Live",None,None,-10)
    for j in (1,2,3):
        add("EQX","Step By Step",j,j*10)
        add("EQY","Step By Step",j,j*20)
    for label in ("6. DL + 0.3 LL - EQX","8. DL + 0.3 LL - EQY"):
        add(label,"Max",None,-123,"Combination")
        add(label,"Min",None,-163,"Combination")
    result=check_combinations(rows)
    assert result["mismatches"] == [6]
    assert result["identical_pairs"] == [[6,8]]
    assert result["comparisons"]["6"]["max_abs_delta"] == 30
    assert result["comparisons"]["8"]["max_abs_delta"] == 0
    rows[-4][7],rows[-3][7]=-113,-133
    result=check_combinations(rows)
    assert result["mismatches"] == [] and result["identical_pairs"] == []
    rows.pop()
    with pytest.raises(ValueError,match="Missing"):
        check_combinations(rows)


def test_negative_direction_is_checked_across_all_steps():
    from components.validation.etabs_wall_combinations import check_combinations, require_consistent_combinations
    rows = [["TABLE"], ["Story","Pier","Output Case","Case Type","Step Type","Step Number","Location",
                        "P","V2","V3","T","M2","M3"], [""]*7+["kN"]*3+["kN-m"]*3]
    for case,step,p in [("Dead",None,-100),("Live",None,-10),
                        ("EQX- P Delta",1,-10),("EQX- P Delta",2,-20),("EQX- P Delta",3,-30)]:
        rows.append(["Story1","P1",case,"LinStatic",None,step,"Bottom",p,0,0,0,0,0])
    for bound,p in [("Max",-73),("Min",-93)]:
        rows.append(["Story1","P1","10. DL + 0.3 LL + EQX- P Delta","Combination",
                     bound,None,"Bottom",p,0,0,0,0,0])
    assert check_combinations(rows)["negative_case_signs_to_review"] == [10]
    with pytest.raises(ValueError,match="negative-direction"):
        require_consistent_combinations(rows)
    rows[-2][7],rows[-1][7]=-113,-133
    assert check_combinations(rows)["negative_case_signs_to_review"] == []
    require_consistent_combinations(rows)


@pytest.mark.parametrize("member", ["Pier", "Spandrel"])
@pytest.mark.parametrize("number,case,alias", [
    (9, "EQX+ P-Delta", "EQX_PD_POS"), (10, "EQX- P Delta", "EQX_PD_NEG"),
    (11, "EQY+ P-Delta", "EQY_PD_POS"), (12, "EQY- P Delta", "EQY_PD_NEG"),
    (17, "EQX+ P-Delta", "EQX_PD_POS"), (18, "EQX- P Delta", "EQX_PD_NEG"),
    (19, "EQY+ P-Delta", "EQY_PD_POS"), (20, "EQY- P Delta", "EQY_PD_NEG"),
])
def test_signed_pdelta_combo_names_and_factors(member, number, case, alias):
    from components.validation.etabs_wall_combinations import require_consistent_combinations
    rows = [["TABLE"], ["Story", member, "Output Case", "Case Type", "Step Type", "Step Number",
                        "Location", "P", "V2", "V3", "T", "M2", "M3"], [""]*7+["kN"]*3+["kN-m"]*3]
    sign = -1 if alias.endswith("NEG") else 1
    steps = [sign*n for n in (10, 20, 30)]
    for name, step, p in [("Dead", None, -100), ("Live", None, -10),
                          *((case, j, v) for j, v in enumerate(steps, 1))]:
        rows.append(["Story1", "A", name, "LinStatic", None, step, "End", p, 0, 0, 0, 0, 0])
    gravity, g = ("DL + 0.3LL", -103) if number < 13 else ("0.9DL", -90)
    label = f"{number}. {gravity} + {alias}"
    for bound, extreme in [("Max", max), ("Min", min)]:
        rows.append(["Story1", "A", label, "Combination", bound, None, "End",
                     g + extreme(steps), 0, 0, 0, 0, 0])
    require_consistent_combinations(rows)
    rows[-1][2] = label.replace("EQX", "EQY") if "EQX" in alias else label.replace("EQY", "EQX")
    with pytest.raises(ValueError, match="Unexpected project combination"):
        require_consistent_combinations(rows)
    rows[-1][2] = label
    rows[-2][7], rows[-1][7] = g - min(steps), g - max(steps)
    with pytest.raises(ValueError, match="Review ETABS"):
        require_consistent_combinations(rows)
