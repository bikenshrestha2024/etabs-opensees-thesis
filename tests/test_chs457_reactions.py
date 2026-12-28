"""Base cut equilibrium checks. [REF docs/validation/CHS457_REACTIONS.md]"""

import numpy as np
import pytest

from components.nbc105 import chs457_reactions as check


def test_cut_inversion_and_common_origin():
    # Signed nodal force (2,3,5) and moment (7,11,13) at (1,4,0).
    cuts = [
        {"axis": 0, "plane_m": 4, "ends_m": [0, 2]},
        {"axis": 1, "plane_m": 1, "ends_m": [3, 5]},
    ]
    local = np.array([[-5, 2, 3, 13, -11, 7], [-5, 3, 2, 13, 7, 11]])
    result = check._wall(cuts, local)
    np.testing.assert_allclose(result, 2 * np.array([2, 3, 5, 27, 6, 8]))


def test_dead_load_below_section_must_be_counted_once():
    pts = np.array([[0.0, 0.0, 0.0], [3.0, 0.0, 0.0]])
    loads = np.zeros((2, 6))
    loads[0, 2] = -7
    reactions = -loads.copy()
    reactions[0, 2] += 60
    elements = reactions + loads
    np.testing.assert_allclose(check._sum(elements, pts), [0, 0, 60, 0, 0, 0])
    assert check._local(elements, reactions, loads) == (0.0, 0.0)
    with pytest.raises(ValueError, match="base node"):
        check._local(elements, reactions, loads * 2)
    # Equal and opposite residuals could evade a resultant check.
    reactions[:, 0] = [1, -1]
    with pytest.raises(ValueError, match="base node"):
        check._local(elements, reactions, loads)


def test_published_balance_reconciles_each_axis_and_moment():
    from pathlib import Path

    from components.nbc105 import chs457_walls as walls
    from components.nbc105.p28_linear import rows

    folder = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Recheck"
    source = rows(folder / "Reactions_Balance.csv")
    summary = rows(folder / "Reactions_Summary.csv")
    layouts = rows(folder / "Forces_Layouts.csv")
    assert len(summary) == len(layouts) == 7 and len(source) == 238
    for r, layout in zip(summary, layouts, strict=True):
        assert (r["layout"], r["trial"]) == (layout["layout"], layout["trial"])
        values = {v["case"]: v for v in source if v["layout"] == r["layout"]}
        assert set(values) == set(walls._cases()) - {"uls_preload", "sls_preload"}
        gravity = values["gravity"]
        assert float(gravity["reactions_Fz_kN"]) == pytest.approx(
            float(layout["gravity_kN"]), abs=0.001
        )
        assert float(gravity["core_direct_Fz_kN"]) == pytest.approx(-865.376, abs=0.001)
        assert float(gravity["direct_base_D_L_kN"]) == pytest.approx(
            2000.053, abs=0.001
        )
        for row in values.values():

            def vector(prefix, row=row):
                return np.array([float(row[prefix + "_" + k]) for k in check.DOF])

            np.testing.assert_allclose(
                vector("cut"),
                vector("core_direct") + vector("core_support"),
                atol=1e-5,
                rtol=0,
            )
            q = vector("applied") + vector("reactions")
            assert (
                max(abs(q[:3])) < 0.001 and max(abs((q - vector("internal"))[3:])) < 0.1
            )
