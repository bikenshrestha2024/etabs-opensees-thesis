"""Checks for the alternative tube. [REF docs/validation/CHS406_THICKNESS.md]"""

import pytest

from components.nbc105 import chs406_thickness as trial


def test_mass_conserves_each_endpoint():
    original = {"1": 10.0, "2": 12.0}
    delta = {1: [0, 0, -9.81], 2: [0, 0, 9.81]}
    trial._mass(original, {"1": 11.0, "2": 11.0}, delta)
    with pytest.raises(ValueError, match="node mass"):
        trial._mass(original, {"1": 9.0, "2": 13.0}, delta)
    with pytest.raises(ValueError, match="different mass nodes"):
        trial._mass(original, {"1": 22.0}, delta)
    with pytest.raises(ValueError, match="unknown mass tag"):
        trial._mass(original, original, {3: [0, 0, 0]})


def test_scope_and_duplicate_layouts(tmp_path):
    with pytest.raises(ValueError, match="trial layouts"):
        trial.build(tmp_path, tmp_path, tmp_path, ("M2",))
    with pytest.raises(ValueError, match="trial layouts"):
        trial.build(tmp_path, tmp_path, tmp_path, ("M1", "M1"))


def test_summary_retains_separate_initial():
    q = {"A": 0.024, "Iy": 0.00045, "E": 210e6, "round_m": [0.4064, 0.020]}
    p = {"frames": [{"properties": q} for _ in range(20)]}
    rows = []
    for i in range(20):
        r = {
            "brace": str(i),
            "tag": trial.forces.BASE + i,
            "full_kN": 6000,
            "yield_kN": 7100,
        }
        for k in (
            "gravity",
            "ULS_gravity",
            "ESM_ULS",
            "MRSM_ULS",
            "ESM_SLS",
            "MRSM_SLS",
            "IS_INITIAL",
        ):
            r[k + "_C_kN"] = 5500
            r[k + "_T_kN"] = 5600
            r[k + "_face"] = 0.81
            r[k + "_full"] = 1.5 if k == "IS_INITIAL" else 0.96
        rows.append(r)
    info = dict.fromkeys(
        (
            "gravity_kN",
            "seismic_kN",
            "preload_kN",
            "min_mass_pct",
            "max_balance_kN",
            "uls_esm_pct",
            "uls_mrsm_pct",
            "sls_esm_pct",
            "sls_mrsm_pct",
            "initial_ratio",
            "trial",
        ),
        0,
    )
    summary = trial._summary("M1", 20.0, info, p, rows)
    assert summary["ESM_ULS_full_flags"] == 0
    assert summary["IS_INITIAL_full_flags"] == 20
    assert summary["ESM_ULS_full"] == 0.96
    assert summary["ESM_ULS_face"] == 0.81
    with pytest.raises(ValueError, match="incomplete leg"):
        trial._summary("M1", 20.0, info, p, rows[:-1])
    with pytest.raises(ValueError, match="inconsistent CHS"):
        trial._summary("M1", 19.05, info, p, rows)
