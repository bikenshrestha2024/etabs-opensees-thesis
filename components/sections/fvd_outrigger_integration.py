"""Size and map diagonal X-brace FVDs at outrigger perimeter-column bays (Malik and Kolay 2023 sizing, project geometry).

[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eqs. 1, 4, 5, 7 and conclusion 3]
[REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711 (diagonal damper projection cos^(1+alpha))]
[REF docs/source/components/sections/fvd_outrigger_integration.py.md]

Reads an assembled ETABS-to-OpenSees export folder READ-ONLY and writes a NEW proposed element-override file (never the existing
OpenSees_Element_Overrides_V125.json). The proposal is inactive (active=False, weight_reviewed=False) and Cd stays None until a damper velocity
amplitude from a linear (alpha = 1) run is supplied, so ``mapping_audit.validate_device`` refuses activation until the analyst finishes the steps.
Units: m, kN, s; K in kN/m; Cd in kN/(m/s)^alpha. Nothing here is a calibration, an NBC 105:2025 load or a native result.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from components.nbc105.constants import GRAVITY_M_S2, NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as _T5_1

PAPER = "Malik and Kolay 2023, Struct. Des. Tall Spec. Build. 32(7), doi:10.1002/tal.2003"
KD_OVER_KC = 10.0  # [REF L017 Sec. 2.2] Kd = 10 Kc


def sha256(path) -> str:
    """[REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def diagonal_cosine_to_vertical(dx: float, dy: float, dz: float) -> float:
    """cos(phi) between a brace axis and the vertical; rise / length. phi = 0 is a vertical damper (the paper's case). [REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if not math.isfinite(length) or length <= 0.0:
        raise ValueError("brace has zero or nonfinite length")
    return abs(dz) / length


def diagonal_cd(c_vertical_equivalent: float, alpha: float, cos_phi: float, n_parallel: int) -> float:
    """Axial Cd of each of ``n_parallel`` identical diagonals that together act as a vertical damper C_v.

    A relative vertical velocity v gives axial velocity v cos(phi); each diagonal's vertical force is Cd (v cos phi)^alpha cos phi, so
    n Cd cos^(1+alpha)(phi) = C_v  ->  Cd = C_v / (n cos^(1+alpha) phi). Rigid-outrigger kinematics, as in the paper. [REF L010, L017]
    """
    if not 0.0 < alpha <= 1.0 or not 0.0 < cos_phi <= 1.0 or n_parallel < 1:
        raise ValueError("need 0 < alpha <= 1, 0 < cos_phi <= 1 and n_parallel >= 1")
    return float(c_vertical_equivalent) / (n_parallel * cos_phi ** (1.0 + alpha))


def diagonal_k(k_vertical_equivalent: float, cos_phi: float, n_parallel: int) -> float:
    """Axial K of each diagonal so that n of them give the vertical stiffness K_v: K = K_v / (n cos^2 phi). [REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    if not 0.0 < cos_phi <= 1.0 or n_parallel < 1:
        raise ValueError("need 0 < cos_phi <= 1 and n_parallel >= 1")
    return float(k_vertical_equivalent) / (n_parallel * cos_phi ** 2)


def read_rows(path):
    """[REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def core_inertia_from_mesh(elements, nodes, thickness_m: float, heights_m):
    """Gross-section moment of inertia (m^4) of the wall mesh about the vertical axis through its centroid, for bending in the XZ plane.

    One horizontal slice at each given height; shells that are absent at that height (openings) are absent from the slice.
    Returns (mean I, min I, max I, mean area, centroid x list). Uncracked; no stiffness modifier applied.
    [REF docs/source/components/sections/fvd_outrigger_integration.py.md]
    """
    shells = []
    for e in elements:
        if e["category"] != "SHEAR WALL":
            continue
        p = [nodes[t] for t in e["node_tags"].split(";")]
        xs, ys, zs = [q[0] for q in p], [q[1] for q in p], [q[2] for q in p]
        shells.append((min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    values, areas, cents = [], [], []
    for z in heights_m:
        parts = []
        for x1, x2, y1, y2, z1, z2 in shells:
            if not z1 <= z < z2:
                continue
            if y1 == y2:   # wall in the XZ plane, thickness along y
                length, xc, i0 = x2 - x1, (x1 + x2) / 2.0, thickness_m * (x2 - x1) ** 3 / 12.0
            else:          # wall in the YZ plane, thickness along x
                length, xc, i0 = y2 - y1, x1, (y2 - y1) * thickness_m ** 3 / 12.0
            parts.append((thickness_m * length, xc, i0))
        area = sum(a for a, _, _ in parts)
        if area <= 0.0:
            raise ValueError(f"no wall shells cut by the slice at z={z}")
        xc = sum(a * x for a, x, _ in parts) / area
        values.append(sum(i0 + a * (x - xc) ** 2 for a, x, i0 in parts))
        areas.append(area)
        cents.append(xc)
    return sum(values) / len(values), min(values), max(values), sum(areas) / len(areas), cents


def build(export_folder, levels, alpha, chi1, thickness_m=None, damper_velocity_m_s=None, repo_root=None):
    """Return (report, proposed_overrides) for the given export folder. No file is written here. [REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    import sys
    if repo_root:
        sys.path.insert(0, str(repo_root))
    from components.sections import damped_outrigger_literature as lit

    folder = Path(export_folder)
    node_rows = read_rows(folder / "ETABS_to_OpenSees_Node_Mapping.csv")
    nodes = {r["opensees_node_tag"]: (float(r["x_m"]), float(r["y_m"]), float(r["z_m"])) for r in node_rows}
    elements = read_rows(folder / "OpenSees_Element_Connectivity.csv")
    sections = read_rows(folder / "OpenSees_Section_Assignment_Audit.csv")
    areas = read_rows(folder / "OpenSees_Area_Section_Assignment_Audit.csv")
    storeys = {int(r["story_number"]): float(r["elevation_m"]) for r in read_rows(folder / "OpenSees_Complete_Story_Masters_V118.csv")}
    weights = read_rows(folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv")

    walls = {r["thickness_m"] for r in areas if r["geometry_category"] == "SHEAR WALL"}
    if thickness_m is None:
        if len(walls) != 1:
            raise ValueError(f"wall thickness is not unique in the export: {sorted(walls)}; pass thickness_m")
        thickness_m = float(next(iter(walls)))
    H = max(z for _, _, z in nodes.values())
    section_by_obj = {r["etabs_object"]: r for r in sections}
    ec_values = {float(r["E_kN_m2"]) for r in sections if r["material_name"] == "M45" and r["E_kN_m2"]}
    wall_mat = {r["material_name"] for r in areas if r["geometry_category"] == "SHEAR WALL"}
    if len(ec_values) != 1 or wall_mat != {"M45"}:
        raise ValueError("expected one concrete modulus for M45 walls and columns; review the export")
    Ec = ec_values.pop()
    heights = [(storeys[k - 1] if k > 1 else 0.0) + 0.5 * (storeys[k] - (storeys[k - 1] if k > 1 else 0.0)) for k in sorted(storeys)]
    I_mean, I_min, I_max, A_core, cents = core_inertia_from_mesh(elements, nodes, thickness_m, heights)
    xc_core = sum(cents) / len(cents)

    weight_kN = sum(_T5_1["dead"] * float(r["dead_load_kN"]) + _T5_1["storage_live"] * float(r["storage_live_load_kN"]) + _T5_1["other_live"] * float(r["other_live_load_kN"]) for r in weights)  # Table 5-1, printed p. 30
    rho = weight_kN / GRAVITY_M_S2 / H  # t/m = kN s^2/m^2: total NBC 105 Table 5-1 mass spread over H (see limitation 3)

    columns = [e for e in elements if e["category"] == "COLUMN"]
    col_xy = {(nodes[t][0], nodes[t][1]) for e in columns for t in e["node_tags"].split(";")}
    wall_ys = sorted({q for e in elements if e["category"] == "SHEAR WALL" for q in {nodes[t][1] for t in e["node_tags"].split(";")}})
    xmin, xmax = min(x for x, _ in col_xy), max(x for x, _ in col_xy)
    outrigger_cols = sorted(c for c in col_xy if c[0] in (xmin, xmax) and wall_ys[0] <= c[1] <= wall_ys[-1])

    selected, rows = [], []
    for e in elements:
        if e["category"] != "BRACE" or int(e["storey_number"]) not in levels:
            continue
        a, b = (nodes[t] for t in e["node_tags"].split(";"))
        if a[1] != b[1]:
            continue  # YZ-plane brace between the perimeter columns: belt, kept as brace
        ends = {(a[0], a[1]), (b[0], b[1])}
        if not ends & set(outrigger_cols):
            continue  # not touching a perimeter outrigger column
        selected.append((e, a, b))

    by_level_side = defaultdict(list)
    for e, a, b in selected:
        side = "west" if min(a[0], b[0]) < xc_core else "east"
        by_level_side[(int(e["storey_number"]), side)].append((e, a, b))

    cd_note = "Cd withheld: needs damper velocity amplitude omega*u0 from a linear (alpha=1) run"
    overrides = {}
    for (level, side), items in sorted(by_level_side.items()):
        x_col = min(c[0] for c in outrigger_cols) if side == "west" else max(c[0] for c in outrigger_cols)
        side_cols = [c for c in outrigger_cols if c[0] == x_col]
        col_areas = []
        for e in columns:
            pts = [nodes[t] for t in e["node_tags"].split(";")]
            if int(e["storey_number"]) == level and any((p[0], p[1]) in side_cols for p in pts):
                s = section_by_obj[e["etabs_object"]]
                col_areas.append(float(s["width_m"]) * float(s["depth_m"]))
        if len(col_areas) != len(side_cols):
            raise ValueError(f"expected one column per outrigger column at storey {level} {side}")
        Ac = sum(col_areas)  # 'one outrigger column' = the pair of perimeter columns (paper Sec. 2.1)
        r = abs(x_col - xc_core)
        eta = storeys[level] / H
        p = lit.malik2023_p(Ec, I_mean, Ac, r)
        flags = lit.malik2023_check_parameters(p, eta, chi1)
        C1 = chi1 * H * math.sqrt(rho * Ec * I_mean) / r ** 2
        assert abs(lit.malik2023_chi1(C1, r, H, rho, Ec, I_mean) - chi1) < 1e-9
        Kc = Ac * Ec / (eta * H)
        Kd = KD_OVER_KC * Kc
        planes = len({(a[1]) for _, a, b in items})
        n_par = len(items)
        cos_phi = sum(diagonal_cosine_to_vertical(b[0] - a[0], b[1] - a[1], b[2] - a[2]) for _, a, b in items) / n_par
        Cd = None
        c_alpha_side = None
        if damper_velocity_m_s is not None:
            c_alpha_side = lit.malik2023_energy_equivalent_C(C1, alpha, 1.0, float(damper_velocity_m_s))
            Cd = diagonal_cd(c_alpha_side, alpha, cos_phi, n_par)
        K = diagonal_k(Kd, cos_phi, n_par)
        sens = {f"{v:g} m/s": diagonal_cd(lit.malik2023_energy_equivalent_C(C1, alpha, 1.0, v), alpha, cos_phi, n_par) for v in (0.02, 0.05, 0.1, 0.2)}
        rows.append(dict(storey=level, side=side, eta=eta, p=p, chi1=chi1, within_paper_ranges=flags, Ac_m2=Ac, r_m=r,
                         C1_side_kN_s_per_m=C1, Kc_side_kN_per_m=Kc, Kd_side_kN_per_m=Kd, n_diagonals=n_par, planes=planes,
                         cos_phi_to_vertical=cos_phi, K_per_diagonal_kN_per_m=K, Cd_per_diagonal=Cd, Cd_sensitivity_by_velocity=sens,
                         etabs_objects=[e["etabs_object"] for e, _, _ in items], solver_elements=[e["element_tag"] for e, _, _ in items]))
        group = dict(source="L017", setup="Malik and Kolay 2023 single damped outrigger; project-geometry sizing (DERIVED_FROM_PUBLISHED)",
                     locator="Eqs. 1, 4, 5, 7; conclusion 3; diagonal projection per Korkmaz 2026 (L010)", use="Diagonal X-brace FVD at outrigger perimeter-column bay",
                     parameters=["K", "Cd", "alpha"])
        for e, a, b in items:
            overrides["FRAME:" + e["etabs_object"]] = dict(
                target="FVD_MAXWELL",
                parameters=dict(K=K, Cd=Cd, alpha=alpha, weight_reviewed=False,
                                source_provenance=dict(groups=[group], reviewed_on="2026-12-10")),
                citation=PAPER, source_property=section_by_obj[e["etabs_object"]]["assigned_section"],
                status="PROPOSED_NOT_CALIBRATED; " + (cd_note if Cd is None else "Cd from supplied damper velocity"))
    report = dict(
        paper=PAPER, levels=list(levels), alpha=alpha, chi1=chi1, H_m=H, Ec_kN_m2=Ec, wall_thickness_m=thickness_m,
        core_I_m4=dict(mean=I_mean, min=I_min, max=I_max), core_area_m2=A_core, core_centroid_x_m=xc_core,
        rho_t_per_m=rho, nbc105_seismic_weight_kN=weight_kN, outrigger_columns_xy=[list(c) for c in outrigger_cols],
        selected_brace_count=len(selected), rows=rows,
        limitations=[
            "Rigid-outrigger kinematics: the diagonal deformation is taken from relative vertical motion only; a flexible truss bay needs the native device benchmark.",
            "Core I is gross (uncracked, no ETABS modifier); the paper's I is also gross.",
            "rho_c is this case's NBC 105 Table 5-1 mass per unit height. For Malik and Kolay, using each prototype's total Table 1 mass divided by height reproduces its Eq. (4) coefficient.",
            "C1 and Kd are treated as totals for the lumped outrigger column pair of one side (paper Sec. 2.1); shared equally by planes and diagonals.",
            "Cd requires omega*u0 from a linear run (paper Eq. 5, iterated); it is left None until supplied.",
            "Levels at eta far from 0.6-0.9 are outside the paper's validated range; see within_paper_ranges."])
    proposal = dict(schema_version=125, active=False, assignments=overrides,
                    note="PROPOSED by fvd_outrigger_integration; inactive; not a calibration; review before copying over anything.")
    return report, proposal


def write_new(out_dir, report, proposal, hashes):
    """Create out_dir (must not exist) and write the proposal, report and input hashes. Refuses to overwrite anything. [REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=False)
    report = dict(report, input_sha256=hashes)
    with open(out / "OpenSees_Element_Overrides_V125_PROPOSED_FVD.json", "x", encoding="utf-8") as f:
        json.dump(proposal, f, indent=2)
    with open(out / "FVD_Outrigger_Sizing_Report.json", "x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return out


def main(argv=None):
    """[REF docs/source/components/sections/fvd_outrigger_integration.py.md]"""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True, type=Path)
    ap.add_argument("--export-folder", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path, help="new folder; must not exist")
    ap.add_argument("--levels", nargs="+", type=int, default=[3, 25])
    ap.add_argument("--alpha", type=float, default=0.5)
    ap.add_argument("--chi1", type=float, default=0.2)
    ap.add_argument("--damper-velocity-m-s", type=float, default=None)
    o = ap.parse_args(argv)
    report, proposal = build(o.export_folder, o.levels, o.alpha, o.chi1, None, o.damper_velocity_m_s, o.repo_root)
    names = ["ETABS_to_OpenSees_Node_Mapping.csv", "OpenSees_Element_Connectivity.csv", "OpenSees_Section_Assignment_Audit.csv",
             "OpenSees_Area_Section_Assignment_Audit.csv", "OpenSees_Complete_Story_Masters_V118.csv", "NBC105_ESM_Story_Weights_Assembled_V118.csv"]
    out = write_new(o.out_dir, report, proposal, {n: sha256(o.export_folder / n) for n in names})
    print("wrote", out)


if __name__ == "__main__":
    main()
