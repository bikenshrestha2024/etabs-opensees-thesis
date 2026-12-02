"""Compare reference equilibrium against the original accumulation algorithm."""
import json
import random

import pytest

from components.validation.etabs_lot_consistency import (
    _f, _FORCE, _ADDITIVE_STEPS, base_reaction_equilibrium,
)


def _original(base_rows, reaction_rows, joints):
    """[REF docs/source/components/validation/etabs_lot_consistency.py.md]
    Six-component check of ETABS Base Reactions against summed joint reactions.

    Joint moments are moved to the Base Reactions reference point with
    M = M_j + r x F. Only additive step types (single/combination values,
    Step By Step, Mode) are compared; Max/Min envelope rows are not additive
    (a sum of per-joint maxima is not the maximum of the sum) and are counted
    but never pass or fail. Returns residuals in kN and kN-m.
    """
    position = {str(r["Element Name"]).strip(): (_f(r["Global X"]), _f(r["Global Y"]), _f(r["Global Z"]))
                for r in joints}
    key = lambda r: (r["Output Case"], r["Case Type"], r.get("Step Type") or "", r.get("Step Number"))
    sums = {}
    for row in reaction_rows:
        name = str(row["Unique Name"]).strip()
        if name not in position:
            raise ValueError("Reaction joint absent from joint table: " + name)
        x, y, z = position[name]
        fx, fy, fz, mx, my, mz = (_f(row[c]) for c in _FORCE)
        acc = sums.setdefault(key(row), [0.0] * 6)
        acc[0] += fx
        acc[1] += fy
        acc[2] += fz
        acc[3] += mx
        acc[4] += my
        acc[5] += mz
        # moments about the origin; shifted to the reference point afterwards
        acc[3] += y * fz - z * fy
        acc[4] += z * fx - x * fz
        acc[5] += x * fy - y * fx
    compared = envelope = 0
    worst = {"force_kN": 0.0, "moment_kNm": 0.0}
    worst_case = {}
    unmatched = []
    seen = set()
    for row in base_rows:
        k = key(row)
        seen.add(k)
        step = k[2]
        if step not in _ADDITIVE_STEPS:
            envelope += 1
            continue
        if k not in sums:
            unmatched.append(k)
            continue
        ref = (_f(row["X"]), _f(row["Y"]), _f(row["Z"]))
        fx, fy, fz, mx, my, mz = sums[k]
        # shift joint-sum moments (about origin) to the reported reference point
        mx -= ref[1] * fz - ref[2] * fy
        my -= ref[2] * fx - ref[0] * fz
        mz -= ref[0] * fy - ref[1] * fx
        force = max(abs(fx - _f(row["FX"])), abs(fy - _f(row["FY"])), abs(fz - _f(row["FZ"])))
        moment = max(abs(mx - _f(row["MX"])), abs(my - _f(row["MY"])), abs(mz - _f(row["MZ"])))
        compared += 1
        if force > worst["force_kN"]:
            worst["force_kN"], worst_case["force"] = force, k[0]
        if moment > worst["moment_kNm"]:
            worst["moment_kNm"], worst_case["moment"] = moment, k[0]
    return {"additive_rows_compared": compared, "envelope_rows_not_additive": envelope,
            "base_rows_without_joint_rows": len(unmatched),
            "joint_rows_without_base_row": len(set(sums) - seen),
            "max_force_residual_kN": worst["force_kN"], "max_moment_residual_kNm": worst["moment_kNm"],
            "worst_case": worst_case, "status": "REFERENCE_ONLY_NOT_NATIVE_SUPPORT_ACCEPTANCE"}


def _fixture(seed, nj, ns):
    rng = random.Random(seed)
    joints = [{"Element Name": str(j), "Global X": rng.uniform(-12, 12),
               "Global Y": rng.uniform(-9, 9), "Global Z": rng.uniform(-1, 1)}
              for j in range(nj)]
    reactions, base = [], []
    for i in range(ns):
        key = {"Output Case": "case" + str(i//10), "Case Type": "LinHist",
               "Step Type": ("Step By Step", "Mode", "Max", "Min", "")[i%5],
               "Step Number": i}
        base.append(dict(key, X=0., Y=0., Z=0.,
                         **{c: rng.uniform(-100, 100) for c in _FORCE}))
        for j in range(nj):
            reactions.append(dict(key, **{"Unique Name": str(j)},
                                  **{c: rng.uniform(-100, 100) for c in _FORCE}))
    return base, reactions, joints


def test_exact_equilibrium_reference():
    for i in range(200):
        base, reactions, joints = _fixture(8317+i, i%12+1, i%16+1)
        if i%3 == 0:
            base = base[1:]
        if i%4 == 0:
            reactions = reactions[1:]
        if i%5 == 0:
            reactions.reverse()
        assert json.dumps(base_reaction_equilibrium(iter(base), iter(reactions), iter(joints))) == json.dumps(_original(base, reactions, joints))


@pytest.mark.parametrize("value", [None, "", True, float("nan"), float("inf"), "bad"])
def test_invalid_components_are_still_rejected(value):
    base, reactions, joints = _fixture(42, 2, 3)
    # Even an envelope's joint rows must pass the numeric source validation.
    reactions[-1]["MZ"] = value
    with pytest.raises(ValueError) as old:
        _original(base, reactions, joints)
    with pytest.raises(ValueError) as new:
        base_reaction_equilibrium(base, reactions, joints)
    assert str(old.value) == str(new.value)


def test_missing_joint_and_missing_component():
    base, reactions, joints = _fixture(42, 2, 1)
    reactions[0]["Unique Name"] = "unknown"
    with pytest.raises(ValueError, match="Reaction joint absent from joint table"):
        base_reaction_equilibrium(base, reactions, joints)
    reactions[0]["Unique Name"] = "0"
    del reactions[0]["FX"]
    with pytest.raises(KeyError, match="FX"):
        base_reaction_equilibrium(base, reactions, joints)
