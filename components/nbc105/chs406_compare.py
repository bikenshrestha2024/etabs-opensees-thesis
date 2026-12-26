"""Reconcile the 20 mm common-bar archive with two controlled M45 stiffness runs.
[REF docs/validation/CHS406.md]
"""

import json
from math import isclose
from pathlib import Path

import numpy as np

from components.nbc105 import chs406_thickness as tube
from components.nbc105 import chs457, p28_move
from components.nbc105 import chs457_forces as forces
from components.nbc105 import chs457_walls as walls
from components.nbc105.chs406_transfer import LIMIT
from components.nbc105.p28_linear import NAMES, require, save, sha256_file

KEY = "ESM_ULS_E_Y_NEG_PARALLEL_YEminus"
PIER = "Y12_Z45.6-49.4_X6-12"
ARCHIVE = "20261226_200707"


def _gross(root, n):
    spec, p = tube._plan(root, n)
    spec.pop("wall_trial")
    spec["control"] = "GROSS_M45_20"
    return spec, p


def solve_gross(root, study, n):
    """Rerun only the gross stiffness control using P-Delta and the same weights. [REF docs/validation/CHS406.md]"""
    from contextlib import redirect_stdout

    spec, _ = _gross(root, n)
    folder = study.with_name("CHS406_GROSS45_20") / "Run"
    folder.mkdir(parents=True, exist_ok=True)
    with (
        (folder / (n + ".log")).open("x", encoding="utf8") as out,
        redirect_stdout(out),
    ):
        p28_move._solve(
            root / "OpenSees_Python" / chs457.EXPORT / "Run",
            folder / n,
            n,
            spec,
            chs457.SOURCE[n],
        )


def _source(root, n, study=None):
    folder = root.parent / "Common480_CHS406x20_P28" / n
    design = (
        folder
        / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
        / ARCHIVE
        / "Reinforcement_Design.json"
    )
    if study is not None and study.name == "NET20_406":
        design = forces.schedule(root, study, n)
    d = json.loads(design.read_bytes())
    [source] = (folder / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS" / KEY).glob(
        "*/02_RESULTS/Linear_Combination_Source.json"
    )
    x = json.loads(source.read_bytes())
    require(
        d["model_sha256"]
        == x["model_sha256"]
        == sha256_file(folder / "OpenSees_Complete_Model_Data_V118.json")
        and x["geometry"] == "First-order elastic"
        and x["stiffness_basis"] == "LEGACY_GROSS_SHELL"
        and len(set(x["physical_supports"])) == 32
        and d["earthquake_method"] == "MRSM and ESM",
        "changed common study",
    )
    return (
        d,
        x,
        source,
        {
            "model_sha256": d["model_sha256"],
            "design_sha256": sha256_file(design),
            "source_sha256": sha256_file(source),
        },
    )


def _ratios(vrc, vplate):
    """Vplate is explicitly identified as recorded or inferred in each row."""
    total = vrc + vplate
    return {
        "RC_kN": vrc,
        "plate_kN": vplate,
        "total_kN": total,
        "RC_on_600": vrc * 1000 / (600 * 4800 * LIMIT),
        "RC_on_572": vrc * 1000 / (572 * 4800 * LIMIT),
        "total_on_600": total * 1000 / (600 * 4800 * LIMIT),
        "total_on_572": total * 1000 / (572 * 4800 * LIMIT),
    }


def _cases(root, study, n):
    d, x, source, _ = _source(root, n, study)
    base = {
        "layout": n,
        "wall_card": "gross",
        "geometry": x["geometry"],
        "Y_kN": x["esm_axes"]["Y"]["base_shear_kN"],
    }
    if n == "M1":
        [b] = [r for r in d["braces"] if r["brace"] == "1232"]
        pin = forces.rd.brace_strengths(
            1e6 * chs457.round_section(*tube.SIZE)[0],
            b["slenderness"] * b["length_m"] / b["effective_length_m"],
            345,
            b["buckling_alpha"],
        )[1]
        yield dict(
            **base,
            brace="1232",
            compression_kN=b["compression_kN"],
            face_m=b["effective_length_m"],
            pin_m=b["length_m"],
            face_kN=b["buckling_kN"],
            pin_kN=pin,
            face_use=b["use"],
            pin_use=b["compression_kN"] / pin,
        )
    else:
        from components.nbc105.p28_linear import rows

        [w] = [r for r in d["walls"] if r["pier"] == PIER]
        [raw] = [
            r
            for r in rows(source.with_name("Native_Wall_Section_Actions.csv"))
            if r["member"] == PIER and r["cut"] == "BOTTOM"
        ]
        v = abs(float(raw["V_in_kN"]))
        require(
            isclose(v, w["V_kN"]) and isclose(v / 2880, w["shear_stress_MPa"]),
            "different wall case",
        )
        yield dict(
            **base,
            pier=PIER,
            plate_basis="Inferred from Vplate / Vrc",
            **_ratios(v, v * w["plate_share"]["V"]),
        )
    for gross in (True, False):
        from components.nbc105.chs406 import NET20
        alt = study.with_name("CHS406_GROSS45_20" if gross else "CHS406_NET45_20")
        if not gross and study.name == NET20:
            alt = study
        folder = alt / "Run" / n
        spec, p = (_gross if gross else tube._plan)(root, n)
        trial = json.loads((folder / "Trial.json").read_bytes())
        response = json.loads((folder / "complete.json").read_bytes())
        files = p28_move.receipt(folder)
        require(
            all(trial[k] == v for k, v in json.loads(json.dumps(spec)).items())
            and response["stage"] == "all"
            and isclose(
                response["uls"]["reference"]["Y"]["esm_kN"], base["Y_kN"], abs_tol=0.001
            ),
            "unmatched control",
        )
        base.update(wall_card="gross" if gross else "net", geometry="P-Delta")
        if n == "M1":
            a, place, groups = forces._actions(root, alt, n, p, response, files)
            [row] = [
                r
                for r in forces._braces(n, p, a, place, groups)
                if str(r["brace"]) == "1232"
            ]
            require(
                isclose(row["face_kN"], b["buckling_kN"])
                and isclose(row["full_kN"], pin),
                "brace resistance mismatch",
            )
            yield dict(
                **base,
                brace="1232",
                compression_kN=row["ESM_ULS_C_kN"],
                face_m=row["face_m"],
                pin_m=row["full_m"],
                face_kN=row["face_kN"],
                pin_kN=row["full_kN"],
                face_use=row["ESM_ULS_face"],
                pin_use=row["ESM_ULS_full"],
            )
        else:
            _, cuts, piers = walls._recover(
                root, folder, n, walls.sections(root, n), files
            )
            [j] = [i for i, pier in enumerate(piers) if pier["member"] == PIER]
            rc, steel, corner = np.array(cuts)[walls._cases().index(KEY), :, j, 0, 1]
            require(rc * steel > 0 and abs(corner) < 1e-9, "unmatched sign or corner")
            yield dict(
                **base,
                pier=PIER,
                plate_basis="Recorded shell resultants",
                **_ratios(abs(rc), abs(steel)),
            )


def build(root, study):
    """Read all seven 20 mm designs and independently recheck the two governing cases. [REF docs/validation/CHS406.md]"""
    root, study = Path(root), Path(study)
    data = []
    for n in NAMES:
        d, x, _, hashes = _source(root, n, study)
        row = {
            "layout": n,
            "archive": forces.schedule(root,study,n).parent.name if study.name=="NET20_406" else ARCHIVE,
            "approved": d["approved"],
            "geometry": x["geometry"],
            "stiffness": x["stiffness_basis"],
        }
        wall = x["wall"]
        row["H_m"] = wall["seismic_height_m"]
        hosts = set(x["damper_hosts_left_out"])
        row["damper_legs"] = len(hosts)
        devices = d.get("dampers", [])
        require(len(devices) == int(bool(hosts)), "missing or extra FVD envelope")
        if hosts:
            [device] = devices
            require(
                int(device["legs"]) == len(hosts)
                and isclose(float(device["use"]), max(
                    device["design_force_kN"] / device["rated_force_kN"],
                    device["design_stroke_mm"] / device["rated_stroke_mm"],
                )),
                "inconsistent FVD envelope",
            )
        for key in ("storey", "design_force_kN", "rated_force_kN",
                    "design_stroke_mm", "rated_stroke_mm", "use", "demand_from"):
            row["FVD_" + key] = devices[0][key] if devices else ""
        row["FVD_not_satisfied"] = d["summary"].get("dampers", {}).get("not_satisfied", 0)
        require(
            len(hosts) == len(x["damper_hosts_left_out"])
            and len(d["braces"]) == d["summary"]["braces"]["designed"]
            and hosts.isdisjoint(str(b["brace"]) for b in d["braces"]),
            "check duplicate or overlapping FVD and CHS assignments",
        )
        for axis, values in x["esm_axes"].items():
            row[axis + "_Aw_m2"] = wall["aw_evidence"][axis]["selected_m2"]
            for key in ("empirical_s", "rayleigh_s", "adopted_s", "base_shear_kN"):
                row[axis + "_" + key] = values[key]
        for family in (
            "beams",
            "columns",
            "walls",
            "coupling_beams",
            "braces",
            "slabs",
            "joints",
        ):
            for k in ("designed", "not_satisfied", "highest_use"):
                row[family + "_" + k] = d["summary"][family].get(k, "")
        data.append(dict(**row, **hashes))
    save(study / "Comparison/Archive.csv", data)
    for n in ("M1", "M3"):
        save(study / "Comparison" / (n + ".csv"), list(_cases(root, study, n)))
