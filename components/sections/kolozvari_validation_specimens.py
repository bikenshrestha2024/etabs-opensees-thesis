"""Properties of the non-rectangular wall specimens used to validate SFI-MVLEM-3D and E-SFI-MVLEM-3D (U-shaped TUA-TUD, C-shaped TUC, box walls SD-06-00/45).

[REF L047 Kolozvari et al. 2021, J. Build. Eng. 44, 102946, Table 2 and Sec. 5.1]
[REF L007 Kolozvari et al. 2023, Eng. Struct. 294, 116700, Tables 1-3]
[REF components/sections/verified_source_values.py (register keys kolozvari2021.*, kolozvari2023.*)]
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
