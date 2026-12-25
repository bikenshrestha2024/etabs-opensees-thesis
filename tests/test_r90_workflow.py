"""R90 history links, separate bounds and specimen checks. [REF docs/validation/R90_HISTORY_LINKS.md]"""

import math

import pytest

from components.model import r90_workflow as wf
from components.model.run_all_checks import make_jobs
from components.nbc105.r90_checks import sensitivity_bounds
from components.nonlinear_time_history.damped_outrigger import make_plan
from components.sections import retained_fvd as rf
from components.sections.coupling_beam_hinge import D80_PINCH, hinge_material
from components.sections.r90_pinching import trace


def table(name):
    return wf.rows(rf.REPORT / (name + ".csv"))


def test_assignment_counts_and_scaling():
    for n, row in enumerate(sorted(table("Selection"), key=lambda v: v["layout"])):
        evidence = rf.linear_evidence(row)
        a = evidence["assignment"]
        assert a["layout"] == f"M{n}"
        assert int(a["steel"]) == [0, 20, 0, 56, 36, 112, 72][n]
        assert int(a["legs"]) == [0, 0, 20, 0, 20, 0, 40][n]
        assert not int(a["legs"]) or float(a["Cd"]) == 5200
        assert a["supports"] == "32" and a["initial_cases"] == a["pairs"] == "8"
        assert abs(float(a["residual_kN"])) < 1e-3 and a["design_combinations"] == "49"
        for v in evidence["scaling"]:
            assert float(v["mass_pct"]) >= 90
            assert math.isclose(
                float(v["scaled_kN"]), max(float(v["esm_kN"]), float(v["mrsm_raw_kN"]))
            )
            assert float(v["displacement_factor"]) == 1


@pytest.mark.parametrize("stage", ["LTHA", "NLTHA_RC", "NLTHA_TOWER"])
def test_linked_plan_waits_for_correct_state(stage, tmp_path):
    jobs = {
        v["key"]: v
        for v in make_jobs(
            tmp_path,
            tmp_path,
            stages=[stage],
            states=["ULS"],
            history_state="SLS",
            linked_history=True,
            events=["Chi-Chi"],
            orientations=["YX"],
        )
    }
    assert jobs["MRSM_SLS"]["needs"] == ["DRIFT_SLS"]
    job = jobs[stage + "_Chi-Chi_YX_SLS"]
    assert "MRSM_SLS" in job["needs"] and "{mrsm}" in job["command"]
    assert (tmp_path / "DRIFT_SLS" / "ESM_Drift_and_PDelta.json").as_posix() in [
        s.replace(chr(92), "/") for s in job["command"]
    ]
    assert ("MODAL_SLS" in job["needs"]) == (stage == "LTHA")


def test_spectrum_does_not_scale_drift_or_reduce_larger_modal_force():
    site = dict(zip(wf.SITE, ["C", 0.35, 1.0, 3.5, 1.4, 1.2], strict=True))
    esm = {
        "model_sha256": "m",
        "config_sha256": "c",
        "limit_state": "ULS",
        "site": site,
        "esm_axes": {
            a: {"seismic_weight_kN": 1000.0, "adopted_s": 1.0, "base_shear_kN": 100.0}
            for a in "XY"
        },
    }
    ref = {
        "soil": "C",
        "Z": 0.35,
        "I": 1.0,
        "R_mu": 3.5,
        "Omega_u": 1.4,
        "Omega_s": 1.2,
        "esm_reference_period_s": 1.0,
        "esm_reference_weight_kN": 1000.0,
        "esm_reference_design_cd": 0.1,
    }
    spectrum = {
        a + "_" + e: {
            "axis": a,
            "model_sha256": "m",
            "limit_state": "ULS",
            "support_case": "PHYSICAL_32",
            "gravity_profile": "SEISMIC_SOURCE",
            "seismic_mass_policy": "SOURCE_DISTRIBUTED",
            "mass_participation_percent": 92.0,
            "spectrum_basis": ref,
            "unscaled_modal_base_shear_kN": 120.0,
            "reference_ESM_base_shear_kN": 100.0,
            "force_scale": 1.0,
            "scaled_modal_base_shear_kN": 120.0,
            "displacement_scale_from_7_5": 1.0,
        }
        for a in "XY"
        for e in ("E0", "Eplus", "Eminus")
    }
    assert len(wf.check_spectrum(esm, spectrum, "m", "c", "ULS")) == 6
    for key, value in [
        ("force_scale", 0.8),
        ("displacement_scale_from_7_5", 1.25),
        ("mass_participation_percent", 89),
        ("model_sha256", "other"),
    ]:
        with pytest.raises(ValueError):
            wf.check_spectrum(
                esm,
                {**spectrum, "X_E0": {**spectrum["X_E0"], key: value}},
                "m",
                "c",
                "ULS",
            )


def test_bounds_leave_flags_visible():
    shear = list(sensitivity_bounds(table("ShearChecks")))
    assert len(shear) == 70
    for kind, d, g in [("PIER", 350, 182), ("COUPLING_BEAM", 388, 320)]:
        own = [
            v
            for v in shear
            if (v["state"], v["kind"], v["method"]) == ("ULS", kind, "MRSM")
        ]
        assert sum(v["flagged"] for v in own) == d
        assert sum(v["over_gross"] for v in own) == g
    data = table("BraceFactors")
    assert len(data) == 184
    full = [q for q in data if float(q["factor"]) == 2.75]
    assert [sum(float(q[k]) > 1 for q in full) for k in ["use_500", "use_550"]] == [
        46,
        44,
    ]


def test_fit_is_separate_and_specimen_specific(tmp_path):
    (tmp_path / "D80-1.5_partial.txt").write_bytes(b"altered")
    with pytest.raises(ValueError, match="revision"):
        trace(tmp_path, "D80-1.5")
    assert D80_PINCH == (0.94, 0.99)
    plan = make_plan(
        event="Kobe",
        orientation="YX",
        limit_state="ULS",
        level="NONLINEAR_RC",
        hinge_pinching="D80_FIT",
    )
    assert plan["hinge_pinching"] == "D80_FIT"
    kind, args = hinge_material([(1, 2), (2, 2), (3, 1)], "D80_FIT")
    assert kind == "Hysteretic" and tuple(args[-5:-3]) == D80_PINCH
    data = table("PinchingFit")
    assert len(data) == 18
    for sample in ("D80-1.5", "D80-2.5"):
        for phase in ("2-3%", "4%", "6%"):
            err = {
                (float(q["pinchX"]), float(q["pinchY"])): float(q["normalized_rmse"])
                for q in data
                if q["specimen"] == sample and q["range"] == phase
            }
            assert (err[D80_PINCH] > err[(1, 1)]) == (
                sample == "D80-2.5" and phase == "2-3%"
            )


@pytest.mark.parametrize("span,limit", [(1.5,5400), (2.0,10800), (3.0,13500)])
def test_is_face_limit_keeps_diagonal_group_separate(span,limit):
    from components.nbc105.r90_checks import longitudinal_limit
    beam = dict(beam="B", span_m=span, depth_m=1.5, thickness_m=.6, diagonal_provided_mm2=20000)
    item = longitudinal_limit(beam)
    assert item["limit_per_face_mm2"] == pytest.approx(limit)
    assert item["status"].startswith("OPEN")


def test_separate_member_scopes_and_counts():
    from components.nbc105.r90_checks import summary_rows
    def check(peak):
        return dict(layout="M3", method="ESM", state="ULS", group="Beam", checked=2, passed=2, highest_use=peak)
    rows = list(summary_rows(dict(
        Combinations=[check(.5),check(.92)],
        Annex_B=[dict(layout="M3", method="ESM",family="BEAM",interaction=1.1,result="FLAG")],
        IS_shear=[dict(layout="M3", method="ESM",state="ULS",kind="PIER",depth_use=.6,any_combination_use=1.2)],
        Details=[dict(layout="M3",check="Practical guidance",result="FLAG")])))
    scopes = {row["scope"]: row for row in rows}
    assert scopes["NBC force"]["checks"] == 4
    assert scopes["NBC force"]["peak_use"] == .92
    assert scopes["NBC force"]["flags"] == 0
    assert {key for key, r in scopes.items() if r["flags"]} == {"Annex B 6.2","IS 8.5.8","Schedule"}


def test_any_combination_classifies_tension_across_states_without_halving_twice():
    from types import SimpleNamespace
    import numpy as np
    from components.nbc105.r90_checks import shear_rows
    names = ["ULS_GRAVITY"] + [f"{method}_{state}_{i}" for method in ("ESM","MRSM")
                               for state,n in [("ULS",8),("SLS",4)] for i in range(n)]
    walls = [dict(kind="PIER" if i<225 else "COUPLING_BEAM", member=str(i),
                  thickness_m=.6,length_m=2.,z_high_m=1.5,z_low_m=0.,material="M45") for i in range(325)]
    beams = [dict(beam=str(i),diagonal_angle_deg=30.) for i in range(225,325)]
    g = np.zeros((25,325,2,6))
    g[...,0] = -10
    g[...,1] = 2000
    g[-1,0,:,0] = 10
    g[13,1,:,0] = 10
    actions = SimpleNamespace(names=names,walls=walls,wall_g=g,wall_e=np.zeros_like(g))
    out = {z["member"]:z for z in shear_rows("M0",actions,beams) if z["method"]=="Gravity"}
    assert out["0"]["all_uls_tension_use"] < 1 < out["0"]["any_combination_use"]
    assert [out[k]["any_combination_limit_MPa"] for k in ("0","1","2","225")] == [2.,2.,4.,2.]


def test_opening_estimate_requires_both_jambs_and_keeps_faces_open():
    from components.nbc105.r90_checks import opening_requirements, yielding_length_mm

    beam = dict(beam="B", opening_m=[8,10], wall_line="X6", z_m=2.3)
    walls = [dict(pier=f"X6_Z0-2.3_X{run}", web_bars=[20,pitch], horizontal_bars=[20,125])
             for run,pitch in [("6-8",100),("10-14",125)]]
    r = opening_requirements(beam,walls)
    assert r["vertical_each_jamb_mm2"] == pytest.approx(20*math.pi*100)
    assert r["horizontal_each_edge_mm2"] == pytest.approx(19*math.pi*100)
    assert r["status"].startswith("OPEN")
    with pytest.raises(ValueError):
        opening_requirements(beam,walls[:1])
    assert yielding_length_mm(45,500,32) == pytest.approx(1644.73684)
    with pytest.raises(ValueError):
        yielding_length_mm(30,500,32)
