"""Properties of the non-rectangular wall specimens used to validate SFI-MVLEM-3D and E-SFI-MVLEM-3D (U-shaped TUA-TUD, C-shaped TUC, box walls SD-06-00/45).

[REF L047 Kolozvari et al. 2021, J. Build. Eng. 44, 102946, Table 2 and Sec. 5.1]
[REF L007 Kolozvari et al. 2023, Eng. Struct. 294, 116700, Tables 1-3]
[REF L043 Kolozvari, Orakcal and Wallace 2018, Computers & Structures 196:246-262, doi:10.1016/j.compstruc.2017.10.010, Tables 1 and 2 (planar walls and columns)]
[REF components/sections/verified_source_values.py (register keys kolozvari2018.*, kolozvari2021.*, kolozvari2023.*)]
[REF docs/source/components/sections/kolozvari_validation_specimens.py.md]

Comparison/validation data only. Not read here (table layout ambiguous in the PDF): bar yield strengths per specimen and boundary reinforcement layouts.
Convergence rates of L007 Table 1 are for the authors' implementation and machine and say nothing about this repository's solver.
"""
from __future__ import annotations

from components.sections import verified_source_values as vsv

U_WALLS = ("TUA", "TUB", "TUC", "TUD")


def u_wall(name: str) -> dict:
    """L047 Table 2 for one U-shaped specimen: tw (mm), f'c (MPa), N/(Ag f'c), horizontal web ratio, shear-span ratios, flange and web widths (mm). [REF L047 Kolozvari 2021 Table 2; L007 Kolozvari 2023 Tables 1-3; docs/source/components/sections/kolozvari_validation_specimens.py.md]"""
    if name not in U_WALLS:
        raise ValueError(f"specimen must be one of {U_WALLS}")
    p = f"kolozvari2021.{name}."
    return {"tw_mm": vsv.value(p + "tw", "mm"), "fc_mpa": vsv.value(p + "fc"), "axial_ratio": vsv.value(p + "axial_ratio"),
            "rho_h_web": vsv.value(p + "rho_h_web"),
            "shear_span": {"NS": vsv.value("kolozvari2021.shear_span.ns"), "EW": vsv.value("kolozvari2021.shear_span.ew")},
            "flange_width_mm": vsv.value("kolozvari2021.flange_width", "mm"), "web_width_mm": vsv.value("kolozvari2021.web_width", "mm")}


def c_wall_tuc() -> dict:
    """L007 Table 2 for the C-shaped TUC (same specimen as the U-wall TUC of L047, tested with a flange condition changed per that paper). [REF L047 Kolozvari 2021 Table 2; L007 Kolozvari 2023 Tables 1-3; docs/source/components/sections/kolozvari_validation_specimens.py.md]"""
    p = "kolozvari2023.tuc."
    return {"tw_mm": vsv.value(p + "tw", "mm"), "fc_mpa": vsv.value(p + "fc"), "axial_ratio": vsv.value(p + "axial_ratio"), "rho_h_web": vsv.value(p + "rho_h_web")}


def box_wall(name: str) -> dict:
    """L007 Table 3: box-wall specimen SD-06-00 (loaded at 0 deg) or SD-06-45 (45 deg). [REF L047 Kolozvari 2021 Table 2; L007 Kolozvari 2023 Tables 1-3; docs/source/components/sections/kolozvari_validation_specimens.py.md]"""
    key = {"SD-06-00": "sd0600", "SD-06-45": "sd0645"}.get(name)
    if key is None:
        raise ValueError("specimen must be SD-06-00 or SD-06-45")
    g = lambda k: vsv.value("kolozvari2023.box." + k)
    gm = lambda k: vsv.value("kolozvari2023.box." + k, "mm")
    return {"hw_mm": gm("hw"), "lw_mm": gm("lw"), "shear_span": g("shear_span"), "rho_v": g("rho_v"), "rho_h": g("rho_h"),
            "fc_mpa": g("fc." + key), "eps_c": g("eps_c"), "fy_mpa": g("fy"), "loading_deg": 0 if key == "sd0600" else 45}


def convergence_report() -> dict:
    """L007 Table 1: analysis steps and current-tangent convergence rate of the three element formulations (runtimes are machine dependent, not stored). [REF L047 Kolozvari 2021 Table 2; L007 Kolozvari 2023 Tables 1-3; docs/source/components/sections/kolozvari_validation_specimens.py.md]"""
    g = lambda k: vsv.value("kolozvari2023.conv." + k)
    return {"steps": int(g("steps")), "increment_in": g("increment_in"),
            "rates": {"SFI-MVLEM": g("rate.sfi_mvlem"), "SFI-MVLEM-3D": g("rate.sfi_mvlem3d"), "E-SFI-MVLEM-3D": g("rate.e_sfi_mvlem3d")}}


SPECIMENS_2018 = ("RW2", "B8", "RW_A20_P10_S63", "RW_A15_P10_S78", "col1", "col2")


def kolozvari2018_specimen(name: str) -> dict:
    """L043 Tables 1 and 2: planar wall (RW2, B8, RW_A20_P10_S63, RW_A15_P10_S78) or column (col1 circular 635 mm, col2 457 mm square) used to validate MVLEM/SFI-MVLEM.

    Lengths in mm, f'c and fy in MPa, N in kN, ratios as fractions. ``rho_h`` is the web (walls) or transverse (columns) horizontal ratio and ``rho_v`` the
    BOUNDARY (walls) or vertical (columns) ratio as printed; the B8 web vertical ratio 0.29 percent is not registered. ``t_mm`` is the wall thickness (B8: web
    102 mm; its 305 mm boundary thickness is not registered); columns have no t. Comparison/validation data only: specimen properties are not parameters of
    the thesis building. [REF L043 Kolozvari 2018 Tables 1 and 2; docs/source/components/sections/kolozvari_validation_specimens.py.md]
    """
    if name not in SPECIMENS_2018:
        raise ValueError(f"specimen must be one of {SPECIMENS_2018}")
    p = f"kolozvari2018.{name}."
    out = {"name": name, "kind": "column" if name.startswith("col") else "wall",
           "L_mm": vsv.value(p + "L", "mm"), "H_mm": vsv.value(p + "H", "mm"), "fc_mpa": vsv.value(p + "fc"), "fy_mpa": vsv.value(p + "fy"),
           "N_kN": vsv.value(p + "N"), "axial_ratio_printed": vsv.value(p + "axial_ratio"), "rho_h": vsv.value(p + "rho_h"), "rho_v": vsv.value(p + "rho_v")}
    if out["kind"] == "wall":
        out["t_mm"] = vsv.value(p + "t", "mm")
    return out


def kolozvari2018_axial_ratio_check(name: str) -> dict:
    """Recompute N/(Ag f'c) from the printed N, f'c and the gross section and compare with the printed ratio (rectangular walls, col1 circular, col2 square).

    B8 is a barbell wall whose flange geometry is not registered, so it is refused. The check is a transcription control, not a validation:
    col1 prints phi 635 mm together with phi 24 in (= 610 mm), and its recomputed ratio does not equal the printed 0.070 for either diameter
    (documented discrepancy, see the guide). [REF L043 Kolozvari 2018 Table 1; docs/source/components/sections/kolozvari_validation_specimens.py.md]
    """
    import math
    sp = kolozvari2018_specimen(name)
    if name == "B8":
        raise ValueError("B8 is a barbell wall; the flange geometry is not registered")
    if name == "col1":
        area = math.pi / 4.0 * sp["L_mm"] ** 2
    elif name == "col2":
        area = sp["L_mm"] ** 2
    else:
        area = sp["L_mm"] * sp["t_mm"]
    ratio = sp["N_kN"] * 1000.0 / (area * sp["fc_mpa"])
    return {"recomputed": ratio, "printed": sp["axial_ratio_printed"], "relative_difference": ratio / sp["axial_ratio_printed"] - 1.0}
