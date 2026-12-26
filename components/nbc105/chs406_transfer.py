"""Same-face wall transfer and plate connection screens, CHS406 net M45.
[REF docs/validation/CHS406.md]
"""

import json
from math import isclose, sqrt

import numpy as np

from components.nbc105 import chs457_plate as plate
from components.nbc105 import chs457_transfer as transfer
from components.nbc105 import chs457_walls as walls
from components.nbc105 import p28_connectors as stud
from components.nbc105.p28_linear import require, rows, save, sha256_file

LIMIT = 0.62 * sqrt(45)


def _section(total, steel):
    # NBC 105:2025 Annex A §5.2, pp. 76–77. Invert the rectangular
    # section inequality as a sizing bound only. Stiffness would change.
    need = transfer._share(total, steel, 6000)
    required = abs(total) * 1000 / (4800 * LIMIT)
    return {
        **need,
        "min_RC_mm_at_fixed_V": required,
        "min_gross_mm_with_plate_at_fixed_V": required + 28,
        "RC_only_demand_MPa": abs(total) * 1000 / (4800 * 572),
        "gross_MPa": abs(total) * 1000 / (4800 * 600),
        "limit_MPa": LIMIT,
    }


def _alternate(root, study):
    """Recover all signed M3 20 mm cases, using identical face cuts."""
    from components.nbc105.chs406_thickness import _plan

    n = "M3"
    run = study.with_name(study.name + "_20") / "Run" / n
    signed = json.loads((run / "Verified.json").read_bytes())
    spec, _ = _plan(root, n)
    actual = json.loads((run / "Trial.json").read_bytes())
    for f in ("Trial.json", "complete.json"):
        require(sha256_file(run / f) == signed[f], "20 mm trial changed")
    require(
        all(actual[k] == v for k, v in json.loads(json.dumps(spec)).items()),
        "different 20 mm assignment",
    )
    _, cuts, piers = walls._recover(root, run, n, walls.sections(root, n), signed)
    labels = walls._cases()
    for line in (6, 12, 18):
        pier = f"Y{line}_Z45.6-49.4_X6-12"
        [j] = [i for i, p in enumerate(piers) if p["member"] == pier]
        ids = [i for i, k in enumerate(labels) if k.startswith("ESM_ULS_")]
        require(len(ids) == 16, "20 mm ESM set")
        cases = np.array(cuts)[ids, :, j, :, 1]
        total = cases.sum(axis=1)
        i, face = np.unravel_index(abs(total).argmax(), total.shape)
        rc, steel, corner = cases[i, :, face]
        yield {
            "layout": n,
            "pier": pier,
            "case": labels[ids[i]],
            "face": ("bottom", "top")[face],
            "total_kN": total[i, face],
            "RC_kN": rc,
            "plate_kN": steel,
            "corner_kN": corner,
        }


def _grid(pitch, k, refine):
    # Condensed slip sensitivity, not an anchor approval. AISC 341-22 H6.6d.
    nx, nz = plate.grid(6000, 3800, pitch)
    x = 3000 + (np.arange(nx) - (nx - 1) / 2) * pitch
    z = 1900 + (np.arange(nz) - (nz - 1) / 2) * pitch
    q = stud.coupon(6000, x, z, np.ones((2, nz, nx), dtype=bool), k, refine)
    group = transfer._concrete(nx, nz, pitch, transfer.PSI)
    return dict(
        pitch_mm=pitch,
        studs_both_faces=2 * nx * nz,
        **q,
        two_face_pryout_kN=2 * group["phi_pryout_kN"],
    )


def build(root, study):
    """Compare two tube sizes with a common transfer model. [REF docs/validation/CHS406.md]"""
    from threadpoolctl import threadpool_limits

    key = [
        "layout",
        "pier",
        "case",
        "face",
        "total_kN",
        "RC_kN",
        "plate_kN",
        "corner_kN",
    ]
    table = []
    from components.nbc105.chs406 import NET20
    newer = study.name == NET20
    primary = 20 if newer else 19.05
    sources = [(primary, rows(study / "Transfer/Walls.csv"))]
    if not newer:
        sources.append((20, _alternate(root, study)))
    for size, records in sources:
        for r in records:
            v, steel = map(float, (r["total_kN"], r["plate_kN"]))
            require(
                isclose(
                    v, float(r["RC_kN"]) + steel + float(r["corner_kN"]), abs_tol=1e-6
                ),
                "layer balance",
            )
            section = _section(v, steel)
            if size == primary:
                require(
                    isclose(section["gross_index"], float(r["gross_index"])),
                    "different wall cuts",
                )
            table.append(
                dict(
                    tube_mm=size,
                    **{f: r[f] for f in key},
                    **section,
                    bonded_RC_index=abs(float(r["RC_kN"]))
                    * 1000
                    / (4800 * 572 * LIMIT),
                    release="OPEN",
                )
            )
    expected = {(primary, f"M{i}", f"Y{y}_Z45.6-49.4_X6-12")
                for i in range(7) for y in (6, 12, 18)}
    if not newer:
        expected.update((20, "M3", f"Y{y}_Z45.6-49.4_X6-12") for y in (6, 12, 18))
    require(len(table) == len(expected) and
            {(r["tube_mm"],r["layout"],r["pier"]) for r in table} == expected, "storey 13 comparison")
    trials = []
    with threadpool_limits(limits=1):
        for pitch in (150, 125, 100):
            for k, refine in ((25, 1), (100, 1), (100, 2), (400, 1)):
                grid = _grid(pitch, k, refine)
                for demand, force in (
                    (
                        f"ESM maximum absolute P28 cut, {primary}",
                        max(
                            float(r["max_abs_plate_kN"])
                            for r in rows(study / "Transfer/Walls.csv")
                        ),
                    ),
                    ("Expected plate upper target", stud.expected(6000)),
                ):
                    trials.append(
                        dict(
                            target=demand,
                            V_kN=force,
                            **grid,
                            stud_index=force / grid["steel_limit_kN"],
                            group_index=force / grid["two_face_pryout_kN"],
                            slip_mm=grid["peak_slip_mm"]
                            * force
                            / grid["upper_target_kN"],
                            release="OPEN",
                        )
                    )
    save(study / "Interface/Storey13.csv", table)
    save(study / "Interface/Studs.csv", trials)
    return table, trials
