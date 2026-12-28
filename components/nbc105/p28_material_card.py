"""R84/P28 material inventory. Read-only reconstruction without an analysis.
[REF docs/source/components/nbc105/p28_material_card.py.md]
"""

import csv
import json
from pathlib import Path

from components.nbc105.p28_linear import NAMES, require, sha256_file
from components.nonlinear_time_history.designed_reinforcement import DesignedModel
from components.sections.concrete_grade import grade_properties
from components.ui.opensees_studio_case import load_case


class _Capture:
    def __init__(self):
        self.mat = {}
        self.wall = {}

    def uniaxialMaterial(self, kind, tag, *args):
        self.mat[tag] = (kind, *args)

    def nDMaterial(self, kind, tag, rho, h, v, c, *rest):
        require(kind == "FSAM", "panel formulation")
        self.wall[tag] = (c, v)

    def section(self, *args):
        pass

    patch = section
    fiber = section


def _line(k, zone, law, fc, eps, limit, steel, bar, modulus):
    require(0 < fc and 0 < eps and (limit is None or eps < limit), "invalid material")
    return {
        "family": k,
        "region": zone,
        "law": law,
        "peak_MPa": fc,
        "peak_strain": eps,
        "limit_reference": limit,
        "steel": steel,
        "fy_MPa": bar,
        "E_steel_MPa": modulus,
    }


def _lines(m, ops):
    base = m.bar_law()
    for x in m.rows:
        kind = x["kind"]
        if kind in ("BEAM", "COLUMN"):
            for zone, law in (("cover", x["cover_law"]), ("core", x["core_law"])):
                yield _line(
                    kind,
                    zone,
                    law[0],
                    -law[1] / 1000,
                    -law[2],
                    -law[4 if zone == "cover" else 3],
                    base[0],
                    base[1] / 1000,
                    base[2] / 1000,
                )
        else:
            c, v = ops.wall[x["panel_tag"]]
            law = ops.mat[c]
            steel = ops.mat[v]
            yield _line(
                "WALL",
                kind[5:],
                law[0],
                -law[1] / 1000,
                -law[2],
                x.get("eps_cu", x.get("eps_cover_lost")),
                steel[0],
                steel[1] / 1000,
                steel[3] / 1000,
            )


def _evidence(case, digest):
    matches = []
    for path in sorted(
        (case.root / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER").glob(
            "*/Inputs.json"
        )
    ):
        run = path.parent
        card = json.loads(path.read_bytes())
        p = card["plan"]
        if p["level"] != "NONLINEAR_RC" or card["model_sha256"] != case.model_sha256:
            continue
        loc = run / "NONLINEAR_RC" / p["orientation"]
        file = loc / "Designed_Reinforcement_In_Model.json"
        if (
            not file.exists()
            or sha256_file(run / "Reinforcement_Design.json") != digest
        ):
            continue
        data = json.loads(file.read_bytes())
        require(
            data["design_sha256"] == digest
            and data["frame_elements"] == 3750
            and data["wall_shells"] == 3200,
            "mixed receipt",
        )
        if matches:
            require(data["layouts"] == matches[0][1]["layouts"], "mixed materials")
        matches.append((run.name, data))
    return matches


def build(root, out):
    """Replay designed material commands and compare to matched saved assignments.
    [REF docs/source/components/nbc105/p28_material_card.py.md]
    """
    root = Path(root).resolve()
    out = Path(out).resolve()
    require(
        root.name == "Common480_SHS350x16_R84x15_P28" and not out.is_relative_to(root),
        "separate R84 output",
    )
    records = []
    spots = []
    for name in NAMES:
        case = load_case(root / name)
        file = (
            case.root
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
        )
        digest = sha256_file(file)
        design = json.loads(file.read_bytes())
        require(design["model_sha256"] == case.model_sha256, "different model")
        ops = _Capture()
        m = DesignedModel(ops, design, True)
        require(
            len(m.frames(case.payload)) == 3750
            and len(m.walls(case.payload, case.model_sha256)) == 3200,
            "coverage",
        )
        evidence = _evidence(case, digest)
        raw = list(_lines(m, ops))
        for _, receipt in evidence:
            for k in ("BEAM", "COLUMN", "WALL_WEB", "WALL_END_ZONE"):

                def signatures(rows, kind):
                    return {
                        tuple(
                            x.get(key)
                            for key in (
                                "fcc_MPa",
                                "eps_cc",
                                "eps_cu",
                                "fco_MPa",
                                "eps_c0",
                                "eps_cover_lost",
                                "bars",
                                "hoop_mm",
                                "spacing_mm",
                                "horizontal_ratio",
                                "vertical_ratio",
                            )
                        )
                        for x in rows
                        if x["kind"] == kind
                    }

                require(
                    signatures(m.rows, k) == signatures(receipt["layouts"], k)
                    and m.bar_law() == receipt["steel_law"],
                    "receipt disagrees",
                )
        common = {
            "layout": name,
            "design_sha256": digest,
            "model_sha256": case.model_sha256,
            "matched_assignments": len(evidence),
            "example_run": evidence[0][0] if evidence else "",
            "fck_cube_MPa": 45,
            "grade_cylinder_MPa": grade_properties("M45")["fc_cylinder_mpa"],
        }
        for family in ("beams", "columns", "walls", "coupling_beams"):
            members = design[family]
            require(all(x["fck_MPa"] == 45 for x in members), "grade changed")
            x = members[0]
            spots.append(
                dict(
                    **common,
                    family=family,
                    member=x.get("beam", x.get("column", x.get("pier"))),
                    bars=json.dumps(
                        {
                            k: x[k]
                            for k in (
                                "top",
                                "bottom",
                                "side",
                                "bars",
                                "bar_mm",
                                "web_bars",
                                "end_bars",
                                "diagonal_bars",
                                "diagonal_hoops_mm",
                            )
                            if k in x
                        }
                    ),
                    nominal_fy_MPa=design["steel_fy_MPa"],
                )
            )
        for row in sorted({tuple(z.items()) for z in raw}):
            records.append(dict(**common, **dict(row)))
        records.append(
            dict(
                **common,
                family="COUPLING",
                region="hinge",
                law="No separate concrete fibres",
                fy_MPa=design["steel_fy_MPa"],
            )
        )
        print(name, len(evidence), len(raw), flush=True)
    out.mkdir(parents=True, exist_ok=True)
    for key, rows in [("Materials", records), ("Bars", spots)]:
        with (out / (key + ".csv")).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return records


if __name__ == "__main__":
    import sys

    build(*sys.argv[1:])
