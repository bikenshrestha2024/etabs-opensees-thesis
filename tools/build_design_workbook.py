"""Build the design workbook of the thesis building with live formulas, sources and checks.

The design actions come from ``tools/extract_design_demands.py``. Every calculation is an Excel formula, so a changed input
recalculates the design. Yellow cells are design choices. The workbook is a preliminary design for the thesis; it is not an
approval of the structure.

    python tools/build_design_workbook.py --demands excel/verification/thesis_design/demands --output V156_Design_Workbook.xlsx

[REF docs/source/tools/build_design_workbook.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import rc_limit_state_design as rc                       # noqa: E402
from components.shared.calculation_workbook import CalculationBook               # noqa: E402

N = "NBC 105:2025"
AA = "NBC 105:2025 Annex A"
AB = "NBC 105:2025 Annex B"
IS = "IS 456:2000"
S8 = "IS 800:2007"
MODEL = "V156 model file OpenSees_Complete_Model_Data_V118.json"
CHOICE = "Design choice (yellow): may be changed"
LOADS = ("D", "L", "EX", "EY", "ETH")


def read(folder, name):
    """Rows of one demand table with numbers converted."""
    def number(text):
        try:
            return float(text)
        except (TypeError, ValueError):
            return text
    with (Path(folder) / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return [{k: number(v) for k, v in row.items()} for row in csv.DictReader(stream)]


def raw(prefix, head, unit, *, width=8.5, fmt="#,##0.0", loads=LOADS):
    """Input columns of one action for the five load effects."""
    return [dict(key=f"{prefix}_{load}", head=f"{head} {load}", unit=unit, width=width, fmt=fmt) for load in loads]


def quake(p):
    return f"MAX([{p}_EX],[{p}_EY],[{p}_ETH])"


def largest(p, sense=1):
    """Largest value of a signed action in one sense over the combinations of NBC 105:2025 3.6.1."""
    s = "" if sense > 0 else "-"
    return f"{s}({{gD1}}*[{p}_D]+{{gL1}}*[{p}_L]),{s}([{p}_D]+{{lam}}*[{p}_L])+{quake(p)},{s}{{gD3}}*[{p}_D]+{quake(p)}"


def magnitude(p):
    return f"ABS({{gD1}}*[{p}_D]+{{gL1}}*[{p}_L]),ABS([{p}_D]+{{lam}}*[{p}_L])+{quake(p)}"


# =========================================================================== inputs

def inputs(b, d):
    ws = b.sheet("Inputs", "1  Design basis and inputs", "All numbers that the other sheets use. Blue: value taken from a source. Yellow: design choice that you may change. Black: formula.", tab="F2A600")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Materials")
    L("Concrete strength, all members", "fck", 45, "MPa", "", f"{MODEL}; frame and wall property M45", "Used for every concrete member; NBC minimum is M25 above 12 m height", name="fck")
    L("Minimum concrete grade", "fck,min", 25, "MPa", "", f"{AA} 2.1, p. 58", "Building higher than 12 m", name="fck_min")
    L("Concrete grade check", "", '=IF({fck}>={fck_min},"OK","CHECK")', source=f"{AA} 2.1, p. 58", kind="check")
    L("Concrete modulus", "Ec", "=5000*SQRT({fck})", "MPa", "5000 √fck", f"{IS} 6.2.3.1", "Model uses 33,541.02 MPa, the same value", name="Ec", fmt="#,##0")
    L("Reinforcement yield strength", "fy", 550, "MPa", "", "Project detail in components/sections/definitions.py (WALL_REINFORCEMENT_LAYOUT, supplied 2026-10-21); Fe 550 allowed by " + AA + " 2.1, p. 58", "Longitudinal bars and wall steel; elongation above 14.5 % must be shown by mill certificates", name="fy")
    L("Yield strength counted for shear links", "fyv", "=MIN({fy},415)", "MPa", "not above 415", f"{IS} 40.4", "Shear strength of links in beams, columns and spandrels", name="fyv", fmt="0")
    L("Steel modulus", "Es", 200000, "MPa", "", f"{IS} 5.6.3", "Strain compatibility", name="Es", fmt="#,##0")
    L("Design steel stress", "fyd", "=0.87*{fy}", "MPa", "0.87 fy", f"{IS} 36.4.2.1, 38.1", "Flexure and axial force", name="fyd", fmt="0.0")
    L("Structural steel yield strength (braces)", "fyb", 345, "MPa", "", "components/nonlinear_time_history/research_building_materials.py; limit 350 MPa in " + AB + " 2.1, p. 86", "Braces, belt and cap truss", name="fyb")
    b.section(ws, "Cover and bar rules")
    L("Clear cover to links, beams", "c_b", 30, "mm", "", f"{IS} 26.4.2, moderate exposure. " + CHOICE, "Effective depth of beams", name="cov_b", kind="edit")
    L("Clear cover to links, columns", "c_c", 40, "mm", "", f"{IS} 26.4.2.1. " + CHOICE, "Column core size", name="cov_c", kind="edit")
    L("Clear cover to bars, walls", "c_w", 25, "mm", "", "Project wall detail (definitions.py). " + CHOICE, "Wall and lintel core size", name="cov_w", kind="edit")
    b.section(ws, "Geometry")
    for label, sym, value, unit, name in (("Storey height", "h", 3.8, "m", "h"), ("Number of storeys", "n", 25, "-", "ns"), ("Beam width", "b", 600, "mm", "bw"), ("Beam depth", "D", 800, "mm", "bD"),
                                          ("Slab thickness", "Ds", 150, "mm", "hs"), ("Wall thickness", "tw", 600, "mm", "tw"), ("Floor area of one storey", "Af", 480, "m²", "Af")):
        L(label, sym, value, unit, "", MODEL, "", name=name)
    L("Building height", "H", "={h}*{ns}", "m", "n h", MODEL, "Period formula and tall building class", name="H", fmt="0.0")
    b.section(ws, "Load factors")
    L("Dead load factor, gravity", "γD", 1.2, "-", "1.2 DL + 1.5 LL", f"{N} Eq. 3.6 (1), 3.6.1, p. 19", "Gravity combination", name="gD1", fmt="0.0")
    L("Live load factor, gravity", "γL", 1.5, "-", "1.2 DL + 1.5 LL", f"{N} 3.6.1, p. 19", "Gravity combination", name="gL1", fmt="0.0")
    L("Live load factor with earthquake", "λ", 0.3, "-", "DL + λ LL ± E", f"{N} 3.6.1, p. 19-20, Table 5-1, p. 30 (other occupancies)", "Seismic combination and seismic weight; storage would need 0.6", name="lam", fmt="0.0")
    L("Dead load factor, uplift", "γD,min", 0.9, "-", "0.9 DL ± E", f"{N} 3.6.1, p. 19", "Tension in columns, walls and supports", name="gD3", fmt="0.0")
    b.note(ws, "One horizontal direction at a time is used with the response spectrum because the lateral system is parallel to both axes (NBC 105:2025 3.3, p. 18, and 3.6.1, p. 19). The time history applies both components together (3.3, p. 18). "
               "Vertical earthquake load is not required here: no span of 20 m or more, no cantilever above 5 m, no prestressed member, no beam that carries a column and no base isolation (4.3, p. 27).")
    b.section(ws, "Meaning of the five load effects in every table")
    for key, text in (("D", "Dead load: self-weight, finishes, partitions and wall load"), ("L", "Live load, unfactored"), ("EX", "Response spectrum in X: largest of the three runs with eccentricity 0, +5 % and -5 %, forces scaled to the ESM base shear (7.5, p. 41; 5.6, p. 37)"),
                      ("EY", "Response spectrum in Y, same rules"), ("ETH", "Linear time history: mean over eight matched pairs of the larger of both orientations, forces divided by Rμ (8.1.3, p. 42-43; 9.3.2.3, p. 47)")):
        b.note(ws, f"{key}:  {text}")
    p = d["provenance"]
    b.note(ws, f"Model file SHA-256 {p['model_sha256']}. Signs: {p['signs']}. Records: {', '.join(p['pairs'])}.")


def loads(b, d):
    ws = b.sheet("Loads", "2  Gravity loads and seismic weight", "Hand calculation of every load pattern against the load of the OpenSees model.", tab="257DE0")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Unit loads")
    L("Unit weight of concrete in the model", "γc", 24.992618, "kN/m³", "", MODEL + " (properties.weight)", "Self-weight", name="gc", fmt="0.0000")
    L("Unit weight of steel", "γs", 76.9729, "kN/m³", "", "ETABS default for structural steel", "Brace self-weight", name="gs", fmt="0.0000")
    L("Floor finish", "w_f", 1.5, "kN/m²", "", MODEL + " (18,000 kN / 25 / 480 m²)", "Dead load", name="wf", fmt="0.00")
    L("Partitions", "w_p", 1.5, "kN/m²", "", MODEL + " (18,000 kN / 25 / 480 m²)", "Dead load", name="wp", fmt="0.00")
    L("Live load, all floors and the roof", "w_l", 4.0, "kN/m²", "", MODEL + " (48,000 kN / 25 / 480 m²); no separate roof live pattern exists", "Live load", name="wl", fmt="0.00")
    L("Wall line load of one storey", "W_w", 1044, "kN", "", MODEL + " (pattern Wall 26,100 kN / 25)", "Dead load", name="Ww", fmt="#,##0")
    b.section(ws, "Self-weight by hand and in the model")
    rows = (("Slab", "={Af}*{hs}/1000*{gc}*{ns}", "Af Ds γc n", 44986.7), ("Beams", "=30*6*{bw}*{bD}/10^6*{gc}*{ns}", "30 spans of 6 m, full depth (slab overlap counted twice, as in the model)", 53984.1),
            ("Columns", "=(12*1.1^2+6*1.25^2)*{H}*{gc}", "12 of 1100×1100 and 6 of 1250×1250", 56733.9),
            ("Shear walls and lintels", "=((10+10+14)*{tw}/1000*{H}+4*2*1.5*{tw}/1000*{ns})*{gc}", "Wall lines 34 m plus four lintels 2.0×1.5 m per storey", 52934.4),
            ("Braces 350×350×16", "=112*SQRT(6^2+3.8^2)*(4*(350-16)*16)/10^6*{gs}", "112 diagonals of 7.10 m", 1308.8))
    for i, (label, formula, how, model) in enumerate(rows):
        L(f"{label}, by hand", f"W{i + 1}", formula, "kN", how, "Geometry of the model", "", name=f"hand{i}", fmt="#,##0.0")
        L(f"{label}, in the model", f"W{i + 1},m", model, "kN", "", "Gravity run, load by element family (docs/validation/gravity_mesh)", "", name=f"model{i}", fmt="#,##0.0")
        L("Difference", "", f"=ABS({{hand{i}}}/{{model{i}}}-1)", "-", "|hand / model - 1|", "", "", name=f"dif{i}", fmt="0.00%")
        L("Agreement within 1 %", "", f'=IF({{dif{i}}}<=0.01,"OK","REVIEW")', kind="check", source="Statics")
    b.section(ws, "Totals")
    L("Dead load", "D", "={hand0}+{hand1}+{hand2}+{hand3}+{hand4}+({wf}+{wp})*{Af}*{ns}+{Ww}*{ns}", "kN", "self-weight + finish + partitions + wall load", "", "", name="Dtot", fmt="#,##0")
    L("Live load", "L", "={wl}*{Af}*{ns}", "kN", "w_l Af n", "", "", name="Ltot", fmt="#,##0")
    L("Full gravity 1.0 D + 1.0 L", "", "={Dtot}+{Ltot}", "kN", "", "docs/validation/gravity_mesh", "Column and wall base loads", name="Gtot", fmt="#,##0")
    L("Reactions of the OpenSees gravity run", "ΣR", 320047.79, "kN", "", "Gravity run 1.0D + 1.0L, PHYSICAL_32 supports", "", name="Rtot", fmt="#,##0.0")
    L("Hand total against reactions", "", '=IF(ABS({Gtot}/{Rtot}-1)<=0.01,"OK","CHECK")', kind="check", source="Statics", why="Total balance alone does not prove the load path; see sheet Load_Path")
    L("Seismic weight, whole model", "D + λ L", "={Dtot}+{lam}*{Ltot}", "kN", "", f"{N} 5.2, Table 5-1, p. 30", "Model: 286,447.8 kN", name="Whand", fmt="#,##0")
    L("Average dead load per floor area", "", "={Dtot}/({Af}*{ns})", "kN/m²", "", "", "Plausibility: heavy, because of 600 mm core walls and stocky columns", fmt="0.00")


def seismic(b, d):
    ws = b.sheet("Seismic", "3  Spectrum, period and base shear", "NBC 105:2025 spectrum for soil type C, base shear of the equivalent static method and the scaling of the response spectrum.", tab="257DE0")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Site and system")
    L("Zone factor", "Z", 0.35, "-", "", f"{N} 4.1.4, Table 4-5", "Site", name="Z", fmt="0.00")
    L("Importance factor", "I", 1.0, "-", "", f"{N} 4.1.5, Table 4-6 (class I)", "", name="I", fmt="0.0")
    L("Peak spectral shape factor", "α", 2.5, "-", "", f"{N} 4.1.2, Table 4-1 (soil C), p. 22-24", "", name="al", fmt="0.0")
    L("Corner periods", "Ta", 0.1, "s", "", f"{N} Table 4-1 (soil C)", "0 for the equivalent static method", name="Ta", fmt="0.0")
    L("", "Tc", 1.0, "s", "", f"{N} Table 4-1 (soil C)", "", name="Tc", fmt="0.0")
    L("", "Td", 4.0, "s", "", f"{N} Table 4-1 (soil C)", "", name="Td", fmt="0.0")
    L("Ductility factor", "Rμ", 3.5, "-", "", f"{N} 5.3, Table 5-2, p. 32", "Divides elastic forces at ULS", name="Rmu", fmt="0.0")
    L("Overstrength factor, ULS", "Ωu", 1.4, "-", "", f"{N} 5.3, Table 5-2, p. 32", "", name="Ou", fmt="0.0")
    L("Overstrength factor, SLS", "Ωs", 1.2, "-", "", f"{N} 5.3, Table 5-2, p. 32", "", name="Os", fmt="0.0")
    b.section(ws, "Period")
    aw = {"X": (0.075 * 95 ** 0.75 * 1.25 / 2.0386) ** 2, "Y": (0.075 * 95 ** 0.75 * 1.25 / 1.9219797767063125) ** 2}
    for a in "XY":
        L(f"Effective wall area, {a}", f"Aw,{a}", round(aw[a], 5), "m²", "Σ Awi (0.2 + (Lwi/H)²), walls grouped as declared for the project", f"{N} 5.1.2, p. 29-30; docs/nbc105/PROJECT_DECLARATIONS.md section 2", "", name=f"Aw{a}", fmt="0.0000")
        L(f"Empirical period, {a}", f"T,{a}", f"=0.075/SQRT({{Aw{a}}})*{{H}}^0.75", "s", "kt H^0.75, kt = 0.075/√Aw", f"{N} 5.1.2, p. 29", "", name=f"Te{a}")
        L(f"Design period, {a}", f"T1,{a}", f"=1.25*{{Te{a}}}", "s", "1.25 T, not above the Rayleigh period", f"{N} 5.1.3, p. 30", "The modal period is longer (2.06 s in X, 2.82 s in Y), so 1.25 T governs", name=f"T{a}", fmt="0.0000")
    b.section(ws, "Base shear, equivalent static method")
    L("Seismic weight", "W", "=SUM(<Storeys.W>)", "kN", "Σ (D + λ L) of the storeys", f"{N} 5.2, p. 30", "Mass at the supports does not vibrate and is not included", name="W", fmt="#,##0.0")
    for a in "XY":
        L(f"Shape factor, {a}", f"Ch,{a}", f"=IF({{T{a}}}<{{Tc}},{{al}},IF({{T{a}}}<{{Td}},{{al}}*{{Tc}}/{{T{a}}},{{al}}*{{Tc}}*{{Td}}/{{T{a}}}^2))", "-", "α Tc/T for Tc ≤ T < Td", f"{N} Eq. 4.1 (2), p. 22-24", "", name=f"Ch{a}", fmt="0.0000")
        L(f"Elastic spectrum, {a}", f"C(T1),{a}", f"={{Ch{a}}}*{{Z}}*{{I}}", "g", "Ch Z I", f"{N} Eq. 4.1 (1), p. 22", "", name=f"C{a}", fmt="0.0000")
        L(f"Base shear coefficient ULS, {a}", f"Cd,{a}", f"={{C{a}}}/({{Rmu}}*{{Ou}})", "-", "C(T1)/(Rμ Ωu)", f"{N} 6.1.1, p. 38", "", name=f"Cd{a}", fmt="0.00000")
        L(f"Base shear ULS, {a}", f"V,{a}", f"={{Cd{a}}}*{{W}}", "kN", "Cd W", f"{N} Eq. 6.2 (1), p. 38", "Reference for the response spectrum scaling", name=f"V{a}", fmt="#,##0.0")
        L(f"Base shear coefficient SLS, {a}", f"Cs,{a}", f"=0.2*{{C{a}}}/{{Os}}", "-", "0.20 C(T1)/Ωs", f"{N} 4.2, p. 27; 6.1.2, p. 38", "", name=f"Cs{a}", fmt="0.00000")
        L(f"Vertical distribution exponent, {a}", f"k,{a}", f"=IF({{T{a}}}<=0.5,1,IF({{T{a}}}>=2.5,2,1+({{T{a}}}-0.5)/2))", "-", "1 to 2 between 0.5 and 2.5 s", f"{N} 6.3, p. 39", "", name=f"k{a}")
    b.section(ws, "Scaling of the response spectrum")
    scale = {r["axis"]: r for r in d["Spectrum_Scaling"]}
    for a in "XY":
        L(f"Base shear of the spectrum (CQC), {a}", f"V_R,{a}", scale[a]["unscaled_kN"], "kN", "30 modes, 5 % damping", "OpenSees response spectrum run", "", name=f"VR{a}", fmt="#,##0.0")
        L(f"Force scale, {a}", f"f,{a}", f"=MAX(1,{{V{a}}}/{{VR{a}}})", "-", "V / V_R, not below 1", f"{N} 7.5, p. 41", "Multiplies the forces, not the displacements", name=f"f{a}", fmt="0.0000")
        L(f"Scale used in the design tables, {a}", "", f'=IF(ABS({{f{a}}}/{scale[a]["scale"]}-1)<0.0005,"OK","CHECK")', kind="check", source=f"{N} 7.5, p. 41")
    b.note(ws, "The equivalent static method is not permitted at the ultimate state for a building of this height (NBC 105:2025 3.2.1, p. 17). It is used here only as the reference base shear of 7.5. The design forces are those of the response spectrum and of the linear time history.")
    b.section(ws, "Modes of the building with cracked sections")
    cols = [dict(key="mode", head="Mode", fmt="0"), dict(key="period_s", head="Period", unit="s", fmt="0.0000"), dict(key="UX_percent", head="Mass X", unit="%", fmt="0.00"), dict(key="UY_percent", head="Mass Y", unit="%", fmt="0.00"),
            dict(key="RZ_percent", head="Mass RZ", unit="%", fmt="0.00"), dict(key="cx", head="Sum X", unit="%", fmt="0.0", formula="=SUM([:UX_percent])")]
    cols.append(dict(key="cy", head="Sum Y", unit="%", fmt="0.0", formula="=SUM([:UY_percent])"))
    b.table(ws, "Modes", cols, d["Modes"], filters=False)
    L("Mass share with the modes used, X", "", "=MAX(<Modes.cx>)", "%", "", f"{N} 7.3, p. 40-41 (at least 90 %)", "", name="MX", fmt="0.0")
    L("Mass share with the modes used, Y", "", "=MAX(<Modes.cy>)", "%", "", f"{N} 7.3, p. 40-41 (at least 90 %)", "", name="MY", fmt="0.0")
    L("At least 90 % in both directions", "", '=IF(MIN({MX},{MY})>=90,"OK","CHECK")', kind="check", source=f"{N} 7.3, p. 40-41")


def storeys(b, d):
    ws = b.sheet("Storeys", "4  Storey forces, drift and stability", "Storey shear of the three linear methods, design drift against the limits, and the P-Delta index.", columns=[("", 9)] * 24, tab="257DE0")
    c = [dict(key="storey", head="Storey", fmt="0"), dict(key="z_m", head="Level", unit="m", fmt="0.0"), dict(key="height_m", head="Height", unit="m", fmt="0.0"),
         dict(key="dead_kN", head="Dead", unit="kN"), dict(key="live_kN", head="Live", unit="kN"), dict(key="W", head="W = D+λL", unit="kN", formula="=[dead_kN]+{lam}*[live_kN]")]
    for a in "XY":
        c += [dict(key=f"wh{a}", head=f"W z^k {a}", unit="", fmt="#,##0", formula=f"=[W]*[z_m]^{{k{a}}}"),
              dict(key=f"F{a}", head=f"ESM force {a}", unit="kN", formula=f"={{V{a}}}*[wh{a}]/SUM(<Storeys.wh{a}>)")]
    c += [dict(key=f"Vesm{a}", head=f"ESM shear {a}", unit="kN", formula=f"=SUM([F{a}:])") for a in "XY"]
    for a in "XY":
        c += [dict(key=f"mrsm_shear_kN_{a}", head=f"MRSM shear {a}, as analysed", unit="kN"), dict(key=f"mrsm_shear_scaled_kN_{a}", head=f"MRSM shear {a}, scaled", unit="kN"), dict(key=f"ltha_shear_kN_{a}", head=f"LTHA shear {a} / Rμ", unit="kN"),
              dict(key=f"Vd{a}", head=f"Design shear {a}", unit="kN", formula=f"=MAX([mrsm_shear_scaled_kN_{a}],[ltha_shear_kN_{a}])")]
    for a in "XY":
        c += [dict(key=f"mrsm_design_drift_{a}", head=f"MRSM drift {a}", fmt="0.00%"), dict(key=f"ltha_drift_{a}", head=f"LTHA drift {a}", fmt="0.00%"),
              dict(key=f"uls{a}", head=f"ULS drift {a}", kind="check", check=f"ULS drift {a} within 2.5 %", source=f"{N} 5.5.3, p. 37", formula=f'=IF(MAX([mrsm_design_drift_{a}],[ltha_drift_{a}])<=0.025,"OK","CHECK")'),
              dict(key=f"sls{a}", head=f"SLS drift {a} (estimate)", fmt="0.00%", formula=f"=[mrsm_design_drift_{a}]*(0.2/{{Os}})/(1/{{Ou}})"),
              dict(key=f"slsok{a}", head=f"SLS check {a}", kind="check", check=f"SLS drift {a} within 0.6 % (estimate)", source=f"{N} 5.5.3, p. 37", formula=f'=IF([sls{a}]<=0.006,"OK","CHECK")')]
    c += [dict(key="P", head="Gravity above", unit="kN", fmt="#,##0", formula="=SUM([W:])")]
    for a in "XY":
        c += [dict(key=f"th{a}", head=f"P-Δ index {a}", fmt="0.000", formula=f"=[P]*[mrsm_design_drift_{a}]/([mrsm_shear_kN_{a}]*{{Rmu}})")]
    for item in c:
        item.setdefault("width", 10)
    b.table(ws, "Storeys", c, sorted(d["Storeys"], key=lambda r: r["storey"]), freeze=1)
    for text in ("ESM force: Fi = V Wi hi^k / Σ Wj hj^k (NBC 105:2025 6.3, p. 39). MRSM: CQC of 30 modes, scaled by 7.5. LTHA: mean of eight pairs divided by Rμ (8.1.3.2, p. 43).",
                 "Drift: ULS design drift = elastic drift × Rμ (5.5.1.1, p. 36). Limits 0.025 at ULS and 0.006 at SLS (5.5.3, p. 37).",
                 "SLS estimate: drift at ULS times (0.20/Ωs)/(1/Ωu). It keeps the cracked ULS stiffness, which is lower than the SLS stiffness of Table 3-1, so it is on the safe side. A separate SLS model run is still required.",
                 "P-Δ index: gravity above × design drift / (Rμ × storey shear of the same analysis). P-Delta is already in every analysis (geometric stiffness from D + λL, 8.1.1.3, p. 42), so the index is shown for information."):
        b.note(ws, text, width=20)
    sheet, let, f, l_ = b.tables["Storeys"]
    row = b.next_row[ws.title] + 1
    z = (sheet, let["z_m"], f, l_)
    for k, a in enumerate("XY"):
        b.scatter(ws, f"{'A' if a == 'X' else 'L'}{row}", f"Storey shear {a}", "kN", "Level (m)", [(n, (sheet, let[key], f, l_), z, "line") for n, key in ((f"ESM {a}", f"Vesm{a}"), ("MRSM scaled", f"mrsm_shear_scaled_kN_{a}"), ("LTHA mean / Rμ", f"ltha_shear_kN_{a}"))])
        b.scatter(ws, f"{'A' if a == 'X' else 'L'}{row + 24}", f"Design storey drift {a}", "Drift ratio", "Level (m)", [(n, (sheet, let[key], f, l_), z, "line") for n, key in (("MRSM", f"mrsm_design_drift_{a}"), ("LTHA mean", f"ltha_drift_{a}"))])


def combinations(b, d):
    ws = b.sheet("Combinations", "5  Load combinations", "Combinations used in every design table and the analyses they come from.", tab="257DE0")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Strength design, parallel lateral system")
    L("Gravity", "U1", "1.2 D + 1.5 L", "", "", f"{N} Eq. 3.6 (1), p. 19", "Slabs, beams at mid-span, columns")
    L("Earthquake with live load", "U2", "D + λ L ± E", "", "λ = 0.3", f"{N} Eq. 3.6 (1), p. 19-20", "All members")
    L("Earthquake with least gravity", "U3", "0.9 D ± E", "", "", f"{N} Eq. 3.6 (1), p. 19", "Tension in columns and piers, uplift")
    b.section(ws, "Soil pressure, working stress")
    L("Gravity", "S1", "D + L", "", "", f"{N} Eq. 3.7 (1), 3.7, p. 21", "Contact pressure under gravity (sheet Foundation)")
    L("Earthquake with live load", "S2", "D + λ L ± 0.7 E", "", "λ = 0.3", f"{N} Eq. 3.7 (1), 3.7, p. 21", "Contact pressure with earthquake; the allowable pressure may be up to 50 % higher (3.8, p. 21)")
    L("Earthquake with least gravity", "S3", "0.7 D ± 0.7 E", "", "", f"{N} Eq. 3.7 (1), 3.7, p. 21", "Uplift")
    b.section(ws, "Which analysis may be used")
    L("Equivalent static method, ULS", "", "No", "", "Height above the limit", f"{N} 3.2.1, p. 17", "Reference base shear only")
    L("Modal response spectrum", "", "Yes", "", "30 modes, CQC, 5 % damping", f"{N} 3.2.2, p. 17; 7, p. 40-41", "Design forces, scaled to the reference base shear")
    L("Linear time history", "", "Yes", "", "8 matched pairs, both orientations", f"{N} 8, p. 42-43; 9.3.2, p. 46-47", "Design forces, mean of the pairs")
    L("Nonlinear time history", "", "Yes", "", "Hysteresis, strength loss, P-Delta", f"{N} 9.3, p. 45-48", "Verification of the dampers and of yielding; see sheet NLTHA")
    b.note(ws, "Earthquake demand E of a member = largest of the scaled response spectrum in X, in Y and the time-history mean divided by Rμ. No force of the time history is scaled up: NBC 105:2025 asks for the base shear scaling in 7.5 for the response spectrum only.")


# =========================================================================== beams

GROUPS = {"BXF": "X beams between columns", "BXW": "X beams that end at the core", "BYF": "Y beams between columns", "BYW": "Y beams that end at the core"}


def span_key(direction, line, start, storey):
    return f"{direction}|{line:g}|{start:g}|{int(storey)}"


def beam_actions(b, d):
    ws = b.sheet("Beam_Actions", "6a  Beam actions of all 750 spans", "Moments at the support faces and in the span, shears and torsion of every span with the governing combination.", columns=[("", 9)] * 48, tab="00B894")
    rows = []
    for r in d["Beam_Spans"]:
        wall = "WALL" in (r["support_i"], r["support_j"])
        rows.append(dict(r, group=f"B{r['direction']}{'W' if wall else 'F'}", storey=int(r["storey"]), key=span_key(r["direction"], r["line_m"], r["from_m"], r["storey"])))
    c = [dict(key="key", head="Span", width=12), dict(key="storey", head="Storey", fmt="0"), dict(key="group", head="Group"), dict(key="line_m", head="Grid line", unit="m"), dict(key="from_m", head="From", unit="m"), dict(key="to_m", head="To", unit="m"),
         dict(key="face_i_m", head="Face i", unit="m", fmt="0.000"), dict(key="face_j_m", head="Face j", unit="m", fmt="0.000"),
         dict(key="ln", head="Clear span", unit="m", fmt="0.00", formula="=[to_m]-[from_m]-[face_i_m]-[face_j_m]")]
    for p, head in (("Mi", "Face i"), ("Mj", "Face j"), ("Mspan", "Span")):
        c += raw(p, head, "kN m")
    for p, head in (("Vi", "Shear i"), ("Vj", "Shear j")):
        c += raw(p, head, "kN")
    c += raw("T", "Torsion", "kN m")
    c += [dict(key="hog", head="Top steel moment", unit="kN m", formula=f"=MAX(0,{largest('Mi', -1)},{largest('Mj', -1)})"),
          dict(key="sag", head="Bottom steel moment at faces", unit="kN m", formula=f"=MAX(0,{largest('Mi')},{largest('Mj')})"),
          dict(key="span", head="Bottom steel moment in span", unit="kN m", formula=f"=MAX(0,{largest('Mspan')})"),
          dict(key="V", head="Shear from analysis", unit="kN", formula=f"=MAX({magnitude('Vi')},{magnitude('Vj')})"),
          dict(key="Tu", head="Torsion", unit="kN m", formula=f"=MAX({magnitude('T')})"),
          dict(key="Vg", head="Gravity shear 1.0D+0.5L", unit="kN", formula="=(ABS([Vi_D]+0.5*[Vi_L])+ABS([Vj_D]+0.5*[Vj_L]))/2")]
    b.table(ws, "Beams", c, rows, freeze=5)
    b.note(ws, "Sagging moments are positive. Earthquake moments are magnitudes, so both senses are designed for at each face. Moments at the face are interpolated in the element that contains the face. "
               "Gravity shear is that of a simply supported span with 1.0 D + 0.5 L (Annex A 4.1.3 (e), p. 63): half of the load on the span.", width=20)


def beam_needs(d):
    """Largest actions of each beam group and storey, to propose the first bar numbers (the workbook then checks them)."""
    need = {}
    for r in d["Beam_Spans"]:
        g = f"B{r['direction']}{'W' if 'WALL' in (r['support_i'], r['support_j']) else 'F'}"
        e = lambda p: max(r[f"{p}_{x}"] for x in ("EX", "EY", "ETH"))                                                      # noqa: E731,B023
        def big(p, s):                                                                                                       # noqa: E306
            return max(s * (1.2 * r[p + "_D"] + 1.5 * r[p + "_L"]), s * (r[p + "_D"] + .3 * r[p + "_L"]) + e(p), s * .9 * r[p + "_D"] + e(p))   # noqa: B023
        torsion = (abs(r["T_D"] + .3 * r["T_L"]) + e("T")) * (1 + 800 / 600) / 1.7
        top, bottom = max(big("Mi", -1), big("Mj", -1), 0) + torsion, max(big("Mi", 1), big("Mj", 1), big("Mspan", 1), 0) + torsion
        old = need.get((g, int(r["storey"])), (0, 0))
        need[g, int(r["storey"])] = (max(old[0], top), max(old[1], bottom))
    return need


def beam_schedule(b, d):
    ws = b.sheet("Beam_Design", "6b  Beam design: flexure, torsion, shear and ductile detailing", "One line for every beam group and storey (100 beam marks for 750 spans). Yellow: bars and links.", columns=[("", 9)] * 52, tab="00B894")
    need = beam_needs(d)
    rows = []
    for g in GROUPS:
        for s in range(1, 26):
            band = [need[g, k] for k in range(1, 26) if (k - 1) // 3 == (s - 1) // 3]                    # same bars over three storeys
            top, bottom = max(v[0] for v in band), max(v[1] for v in band)
            dia = 25 if max(top, bottom) > 420 else 20
            depth = 800 - 30 - 12 - dia / 2
            count = [max(4, math.ceil(max(rc.tension_steel_mm2(m, 600, depth, 45, 550) * 1.02, 0.24 * math.sqrt(45) / 550 * 600 * depth) / rc.bar_area_mm2(1, dia))) for m in (top, bottom)]
            count[1] = max(count[1], math.ceil(count[0] / 2))
            rows.append(dict(mark=f"{g}-{s:02d}", group=g, storey=s, nt=count[0], nb=count[1], dia=dia, legs=4, dl=12, s1=100, s2=150))
    c = [dict(key="mark", head="Mark", width=10), dict(key="group", head="Group"), dict(key="storey", head="Storey", fmt="0"),
         dict(key="spans", head="Spans", fmt="0", formula='=COUNTIFS(<Beams.group>,[group],<Beams.storey>,[storey])')]
    for key, head, source in (("Mh", "Top moment", "hog"), ("Mf", "Bottom moment, face", "sag"), ("Ms", "Bottom moment, span", "span"), ("Tu", "Torsion", "Tu"), ("Vu", "Shear, analysis", "V"), ("Vg", "Gravity shear", "Vg")):
        c.append(dict(key=key, head=head, unit="kN m" if key[0] in "MT" else "kN", formula=f"=_xlfn.MAXIFS(<Beams.{source}>,<Beams.group>,[group],<Beams.storey>,[storey])"))
    c += [dict(key="ln", head="Clear span", unit="m", fmt="0.00", formula="=_xlfn.MINIFS(<Beams.ln>,<Beams.group>,[group],<Beams.storey>,[storey])"),
          dict(key="nt", head="Top bars", kind="edit"), dict(key="nb", head="Bottom bars", kind="edit"), dict(key="dia", head="Bar", unit="mm", kind="edit"),
          dict(key="legs", head="Link legs", kind="edit"), dict(key="dl", head="Link", unit="mm", kind="edit"), dict(key="s1", head="Link spacing, ends (2d)", unit="mm", kind="edit"), dict(key="s2", head="Link spacing, middle", unit="mm", kind="edit"),
          dict(key="d", head="Effective depth", unit="mm", formula="={bD}-{cov_b}-[dl]-[dia]/2"),
          dict(key="Mt", head="Torsion as moment", unit="kN m", formula="=[Tu]*(1+{bD}/{bw})/1.7"),
          dict(key="Rt", head="M/(b d²) top", unit="MPa", fmt="0.00", formula="=([Mh]+[Mt])*10^6/({bw}*[d]^2)"),
          dict(key="At", head="Top steel needed", unit="mm²", fmt="#,##0", formula="=0.5*{fck}/{fy}*(1-SQRT(1-4.6*[Rt]/{fck}))*{bw}*[d]"),
          dict(key="Rb", head="M/(b d²) bottom", unit="MPa", fmt="0.00", formula="=(MAX([Mf],[Ms])+[Mt])*10^6/({bw}*[d]^2)"),
          dict(key="Ab", head="Bottom steel needed", unit="mm²", fmt="#,##0", formula="=0.5*{fck}/{fy}*(1-SQRT(1-4.6*[Rb]/{fck}))*{bw}*[d]"),
          dict(key="Atp", head="Top steel provided", unit="mm²", fmt="#,##0", formula="=[nt]*PI()/4*[dia]^2"),
          dict(key="Abp", head="Bottom steel provided", unit="mm²", fmt="#,##0", formula="=[nb]*PI()/4*[dia]^2"),
          dict(key="pt", head="Top ratio", fmt="0.00%", formula="=[Atp]/({bw}*[d])"), dict(key="pb", head="Bottom ratio", fmt="0.00%", formula="=[Abp]/({bw}*[d])"),
          dict(key="gap", head="Clear gap of bars", unit="mm", fmt="0", formula="=({bw}-2*({cov_b}+[dl])-MAX([nt],[nb])*[dia])/(MAX([nt],[nb])-1)")]
    for side, steel, moment in (("t", "Atp", "[Mh]+[Mt]"), ("b", "Abp", "MAX([Mf],[Ms])+[Mt]")):
        c += [dict(key=f"x{side}", head=f"xu/d {'top' if side == 't' else 'bottom'}", fmt="0.000", formula=f"={{fyd}}*[{steel}]/(0.36*{{fck}}*{{bw}}*[d])"),
              dict(key=f"Mr{side}", head=f"Design moment of resistance, {'top' if side == 't' else 'bottom'}", unit="kN m", formula=f"={{fyd}}*[{steel}]*[d]*(1-[{steel}]*{{fy}}/({{bw}}*[d]*{{fck}}))/10^6"),
              dict(key=f"u{side}", head=f"Use {'top' if side == 't' else 'bottom'}", fmt="0.00", formula=f"=({moment})/[Mr{side}]")]
    c += [dict(key="okM", head="Flexure", kind="check", check="Beam flexure and torsion", source=f"{IS} Annex G-1.1, 41.4.2", formula='=IF(AND([ut]<=1,[ub]<=1,MAX([xt],[xb])<=0.0035/(0.0055+{fyd}/{Es})),"OK","CHECK")'),
          dict(key="okS", head="Steel limits", kind="check", check="Beam steel ratio, bottom steel and bar gap", source=f"{AA} 4.1.2, p. 60-61; {IS} 26.3.2",
               formula='=IF(AND(MIN([pt],[pb])>=0.24*SQRT({fck})/{fy},MAX([pt],[pb])<=0.025,[Abp]>=0.5*[Atp],MIN([nt],[nb])>=2,[dia]>=12,[gap]>=MAX([dia],25)),"OK","CHECK")'),
          dict(key="Vh", head="Shear at hinging", unit="kN", formula="=[Vg]+1.4*([Mrt]+[Mrb])/[ln]"),
          dict(key="Vd", head="Design shear", unit="kN", formula="=MAX([Vu]+1.6*[Tu]*1000/{bw},[Vh])"),
          dict(key="tv", head="Shear stress", unit="MPa", fmt="0.00", formula="=[Vd]*1000/({bw}*[d])"),
          dict(key="ar", head="Links needed", unit="mm²/m", fmt="#,##0", formula="=[Vd]*10^6/(0.87*{fyv}*[d])"),
          dict(key="ap", head="Links provided", unit="mm²/m", fmt="#,##0", formula="=[legs]*PI()/4*[dl]^2*1000/[s1]"),
          dict(key="sm", head="Largest spacing", unit="mm", fmt="0", formula="=MAX(75,MIN([d]/4,8*[dia],100))"),
          dict(key="uV", head="Use shear", fmt="0.00", formula="=[ar]/[ap]"),
          dict(key="okV", head="Shear and links, ends", kind="check", check="Beam shear at the hinges and link spacing", source=f"{AA} 4.1.3 (e)-(g), p. 62-63; {IS} 40.4, Table 20",
               formula='=IF(AND([uV]<=1,[s1]<=[sm],[tv]<=4,[dl]>=8),"OK","CHECK")'),
          dict(key="tc", head="τc", unit="MPa", fmt="0.00", formula="=0.85*SQRT(0.8*MIN({fck},40))*(SQRT(1+5*MAX(1,0.8*MIN({fck},40)/(689*MIN([pt],[pb]))))-1)/(6*MAX(1,0.8*MIN({fck},40)/(689*MIN([pt],[pb]))))"),
          dict(key="am", head="Links needed, middle", unit="mm²/m", fmt="#,##0", formula="=MAX(0.4*{bw}*1000/(0.87*{fyv}),([Vd]*1000-[tc]*{bw}*[d])*1000/(0.87*{fyv}*[d]))"),
          dict(key="okm", head="Links, middle", kind="check", check="Beam links outside the hinges", source=f"{AA} 4.1.3 (f), p. 63; {IS} 26.5.1.6, 40.4", formula='=IF(AND([legs]*PI()/4*[dl]^2*1000/[s2]>=[am],[s2]<=[d]/2),"OK","CHECK")')]
    b.table(ws, "BeamDesign", c, rows, freeze=3)
    b.section(ws, "Beam size")
    row = b.next_row[ws.title]
    for text in ("Width to depth 600/800 = 0.75 > 0.3 and width above 200 mm (Annex A 4.1.1 (a), (b), p. 60). Depth 800 mm is below a quarter of the smallest clear span (4.75 m / 4 = 1,188 mm), 4.1.1 (c), p. 60.",
                 "Shear at hinging: gravity shear + 1.4 (M hogging at one end + M sagging at the other) / clear span (Annex A Eq. 4.1.3.1-4, p. 62-63). The links in the length 2d carry the whole shear; the concrete share is not counted there (common ductile design rule, conservative).",
                 "Torsion here is compatibility torsion; the model has 10 % of the elastic torsional stiffness (NBC 105:2025 3.4, p. 18). It is still added as an equivalent moment and shear (IS 456 41.3.1, 41.4.2), which is on the safe side.",
                 "Minimum steel 0.24 √fck / fy on each face (Eq. 4.1.2, p. 60); largest ratio 2.5 %; bottom steel at the column face at least half of the top steel (4.1.2 (d), p. 60-61)."):
        b.note(ws, text, width=24)
    return row


def lookup(table, key, mark):
    return f"=INDEX(<{table}.{key}>,MATCH({{{mark}}},<{table}.mark>,0))"


def beam_example(b, d):
    ws = b.sheet("Beam_Example", "6c  Beam design, worked example step by step", "Choose a beam mark in the yellow cell. Every step shows the formula, the clause and the reason.", tab="00B894")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    need = beam_needs(d)
    worst = max(need, key=lambda k: need[k][0])
    b.section(ws, "Beam and its actions")
    L("Beam mark", "", f"{worst[0]}-{worst[1]:02d}", "", "group-storey", "Sheet Beam_Design", "The proposed mark has the largest moment", name="bx_mark", kind="edit")
    for name, sym, key, label, unit in (("bx_Mh", "Mu,top", "Mh", "Hogging moment at the face", "kN m"), ("bx_Mf", "Mu,bot", "Mf", "Sagging moment at the face", "kN m"), ("bx_T", "Tu", "Tu", "Torsion", "kN m"),
                                        ("bx_V", "Vu", "Vu", "Shear from the analysis", "kN"), ("bx_Vg", "Vg", "Vg", "Gravity shear, 1.0 D + 0.5 L", "kN"), ("bx_ln", "ln", "ln", "Clear span", "m"),
                                        ("bx_nt", "nt", "nt", "Top bars", ""), ("bx_nb", "nb", "nb", "Bottom bars", ""), ("bx_dia", "φ", "dia", "Bar diameter", "mm"), ("bx_dl", "φl", "dl", "Link diameter", "mm"),
                                        ("bx_legs", "", "legs", "Link legs", ""), ("bx_s", "s", "s1", "Link spacing at the ends", "mm")):
        L(label, sym, lookup("BeamDesign", key, "bx_mark"), unit, "", "Sheet Beam_Design", "", name=name, fmt="0.0" if unit.startswith("kN") else "0.00" if unit == "m" else "0")
    b.section(ws, "Flexure at the support, top steel")
    L("Effective depth", "d", "={bD}-{cov_b}-{bx_dl}-{bx_dia}/2", "mm", "D - cover - link - φ/2", "Geometry", "", name="bx_d", fmt="0.0")
    L("Equivalent moment of the torsion", "Mt", "={bx_T}*(1+{bD}/{bw})/1.7", "kN m", "Tu (1 + D/b)/1.7", f"{IS} 41.4.2", "Added to the bending moment", name="bx_Mt", fmt="0.0")
    L("Design moment", "Me", "={bx_Mh}+{bx_Mt}", "kN m", "Mu + Mt", f"{IS} 41.4.2", "", name="bx_Me", fmt="0.0")
    L("Limit of the neutral axis", "xu,max/d", "=0.0035/(0.0055+{fyd}/{Es})", "-", "0.0035/(0.0055 + 0.87 fy/Es)", f"{IS} 38.1 (f)", "Steel yields before the concrete crushes", name="bx_xm")
    L("Steel needed", "Ast", "=0.5*{fck}/{fy}*(1-SQRT(1-4.6*{bx_Me}*10^6/({fck}*{bw}*{bx_d}^2)))*{bw}*{bx_d}", "mm²", "0.5 fck/fy (1 - √(1 - 4.6 Mu/(fck b d²))) b d", f"{IS} Annex G-1.1 (b)", "", name="bx_As", fmt="#,##0")
    L("Least steel", "Ast,min", "=0.24*SQRT({fck})/{fy}*{bw}*{bx_d}", "mm²", "0.24 √fck/fy b d", f"{AA} Eq. 4.1.2, p. 60", "Prevents a sudden failure at first cracking", name="bx_Amin", fmt="#,##0")
    L("Steel provided", "Ast,p", "={bx_nt}*PI()/4*{bx_dia}^2", "mm²", "n π φ²/4", "", "", name="bx_Ap", fmt="#,##0")
    L("Enough top steel", "", '=IF({bx_Ap}>=MAX({bx_As},{bx_Amin}),"OK","CHECK")', kind="check", source=f"{IS} Annex G; {AA} 4.1.2, p. 60")
    L("Neutral axis", "xu/d", "={fyd}*{bx_Ap}/(0.36*{fck}*{bw}*{bx_d})", "-", "0.87 fy Ast/(0.36 fck b d)", f"{IS} Annex G-1.1 (a)", "Below the limit: ductile section", name="bx_xu")
    L("Moment of resistance, top steel", "M,h", "={fyd}*{bx_Ap}*{bx_d}*(1-{bx_Ap}*{fy}/({bw}*{bx_d}*{fck}))/10^6", "kN m", "0.87 fy Ast d (1 - Ast fy/(b d fck))", f"{IS} Annex G-1.1 (b)", "Compression steel ignored", name="bx_Mrh", fmt="0.0")
    L("Moment of resistance, bottom steel", "M,s", "={fyd}*{bx_nb}*PI()/4*{bx_dia}^2*{bx_d}*(1-{bx_nb}*PI()/4*{bx_dia}^2*{fy}/({bw}*{bx_d}*{fck}))/10^6", "kN m", "same equation", f"{IS} Annex G-1.1 (b)", "", name="bx_Mrs", fmt="0.0")
    L("Flexure at both faces", "", '=IF(AND({bx_Mrh}>={bx_Me},{bx_Mrs}>={bx_Mf}+{bx_Mt},{bx_xu}<={bx_xm}),"OK","CHECK")', kind="check", source=f"{IS} Annex G")
    b.section(ws, "Shear with plastic hinges at both ends")
    L("Shear at hinging", "Vu,a", "={bx_Vg}+1.4*({bx_Mrh}+{bx_Mrs})/{bx_ln}", "kN", "Vg + 1.4 (M,h + M,s)/L_AB", f"{AA} Eq. 4.1.3.1-4, p. 62-63", "The beam must yield in bending before it fails in shear", name="bx_Vh", fmt="0.0")
    L("Shear with torsion from the analysis", "Ve", "={bx_V}+1.6*{bx_T}*1000/{bw}", "kN", "Vu + 1.6 Tu/b", f"{IS} 41.3.1", "", name="bx_Ve", fmt="0.0")
    L("Design shear", "Vd", "=MAX({bx_Vh},{bx_Ve})", "kN", "larger value", f"{AA} 4.1.3 (e), p. 62", "", name="bx_Vd", fmt="0.0")
    L("Shear stress", "τv", "={bx_Vd}*1000/({bw}*{bx_d})", "MPa", "Vd/(b d)", f"{IS} 40.1", "Must stay below 4.0 MPa (IS 456 Table 20, M40 and above)", name="bx_tv")
    L("Link area needed", "Asv/s", "={bx_Vd}*1000/(0.87*{fyv}*{bx_d})", "mm²/mm", "Vd/(0.87 fyv d)", f"{IS} 40.4 (a)", "Concrete share not counted in the hinge", name="bx_ar")
    L("Link area provided", "", "={bx_legs}*PI()/4*{bx_dl}^2/{bx_s}", "mm²/mm", "legs × area / s", "", "", name="bx_apv")
    L("Largest link spacing", "s,max", "=MAX(75,MIN({bx_d}/4,8*{bx_dia},100))", "mm", "min(d/4, 8 φ, 100), not below 75", f"{AA} 4.1.3 (g), p. 63", "Holds the bars against buckling", name="bx_sm", fmt="0")
    L("Shear and links", "", '=IF(AND({bx_apv}>={bx_ar},{bx_s}<={bx_sm},{bx_tv}<=4),"OK","CHECK")', kind="check", source=f"{AA} 4.1.3, p. 62-63")
    L("Length with close links", "2d", "=2*{bx_d}", "mm", "2 d from each column face", f"{AA} 4.1.3 (f), p. 63", "First link within 50 mm of the face (4.1.3 (h), p. 64)", fmt="0")
    b.section(ws, "Anchorage in an outer column")
    L("Horizontal development length", "l_dh", "={fy}*{bx_dia}/(4.85*SQRT({fck}))", "mm", "fy db/(4.85 √fck)", f"{AA} Eq. 4.4.2 (a), p. 72", "Followed by a standard hook of 12 db inside the confined core", name="bx_ldh", fmt="0")
    L("Room in a 1,100 mm column", "", "=1100-{cov_c}", "mm", "Dc - cover", f"{AA} Eq. 4.4.2 (b), p. 72", "", name="bx_room", fmt="0")
    L("Anchorage fits", "", '=IF({bx_ldh}<={bx_room},"OK","CHECK")', kind="check", source=f"{AA} 4.4.2, p. 72")
    L("Column size against the bar", "20 db", "=20*{bx_dia}", "mm", "column side ≥ 20 db", f"{AA} 4.2.1 (a), p. 64", "Bond of bars that pass through the joint", name="bx_20", fmt="0")
    L("Column is wide enough", "", '=IF({bx_20}<=1100,"OK","CHECK")', kind="check", source=f"{AA} 4.2.1 (a), p. 64")


# =========================================================================== columns

SIZES = {1100: "A", 1250: "B"}
AXIS_RATIOS = (0, .04, .06, .08, .1, .125, .15, .175, .2, .225, .25, .275, .3, .35, .4, .45, .5, .55, .6, .65, .7, .75, .8, .85, .9, .95, 1, 1.05, 1.1, 1.2, 1.35, 1.6, 2, 3, 10)
STATES = tuple((load, sense) for load in ("EX", "EY", "ETH") for sense in ("C", "T"))


def interpolate(n, table, nkey="N", mkey="M"):
    """Moment capacity at the axial force in cell ``n`` from a curve whose axial forces increase down the table."""
    at = f"MATCH({n},<{table}.{nkey}>,1)"
    x0, x1 = f"INDEX(<{table}.{nkey}>,{at})", f"INDEX(<{table}.{nkey}>,{at}+1)"
    y0, y1 = f"INDEX(<{table}.{mkey}>,{at})", f"INDEX(<{table}.{mkey}>,{at}+1)"
    return f"IFERROR(MAX(0.001,{y0}+({n}-{x0})*({y1}-{y0})/({x1}-{x0})),0.001)"


def column_curves(b, d):
    ws = b.sheet("Column_PM", "7a  Columns: bars and axial force-moment curves", "Two column sizes. Strain compatibility with the stress-strain curves of IS 456. The bars in the yellow cells drive every column check.", tab="F47230")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    for size, t in SIZES.items():
        b.section(ws, f"Column {size} × {size}")
        L("Side", "B", size, "mm", "", MODEL, "", name=f"B{t}")
        L("Bars on each face", "m", 6, "-", "", CHOICE, "All faces equal; not more than 10", name=f"m{t}", kind="edit")
        L("Bar diameter", "φ", 28 if size == 1100 else 32, "mm", "", CHOICE, "", name=f"ph{t}", kind="edit")
        L("Link diameter", "φl", 12, "mm", "", CHOICE, "", name=f"pl{t}", kind="edit")
        L("Link legs in each direction", "", 6, "-", "", CHOICE, "Every bar held by a leg or hook", name=f"lg{t}", kind="edit")
        L("Link spacing over the whole height", "s", 100, "mm", "", CHOICE, "The hinge zones at both ends cover most of the 3.0 m clear height", name=f"s{t}", kind="edit")
        L("Number of bars", "", f"=4*{{m{t}}}-4", "-", "4 m - 4", "", "", name=f"nb{t}", fmt="0")
        L("Steel area", "Asc", f"={{nb{t}}}*PI()/4*{{ph{t}}}^2", "mm²", "", "", "", name=f"As{t}", fmt="#,##0")
        L("Steel ratio", "ρ", f"={{As{t}}}/{{B{t}}}^2", "-", "Asc/B²", "", "", name=f"rho{t}", fmt="0.00%")
        L("Distance of the bar centre from the face", "d'", f"={{cov_c}}+{{pl{t}}}+{{ph{t}}}/2", "mm", "", "", "", name=f"dc{t}", fmt="0.0")
        L("Ratio, number and size of bars", "", f'=IF(AND({{rho{t}}}>=0.01,{{rho{t}}}<=0.04,{{nb{t}}}>=8,{{ph{t}}}>=12),"OK","CHECK")', kind="check", source=f"{AA} 4.2.2, p. 65 (1 % to 4 %, 8 bars, 12 mm)")
        L("Least side", "", f'=IF({{B{t}}}>=MAX(300,20*25),"OK","CHECK")', kind="check", source=f"{AA} 4.2.1, p. 64 (300 mm and 20 times the beam bar)")
        L("Short column", "", f'=IF({{h}}*1000/{{B{t}}}<12,"OK","CHECK")', kind="check", source=f"{IS} 25.1.2 (le/D below 12)", why="P-Delta of the storey is in the analysis")
        L("Squash load for the biaxial exponent", "Puz", f"=(0.45*{{fck}}*({{B{t}}}^2-{{As{t}}})+0.75*{{fy}}*{{As{t}}})/1000", "kN", "0.45 fck Ac + 0.75 fy Asc", f"{IS} 39.6", "", name=f"Puz{t}", fmt="#,##0")
        L("Largest axial load with least eccentricity", "Pu,max", f"=(0.4*{{fck}}*({{B{t}}}^2-{{As{t}}})+0.67*{{fy}}*{{As{t}}})/1000", "kN", "0.4 fck Ac + 0.67 fy Asc", f"{IS} 39.3", "Upper bound of the compression", name=f"Pmax{t}", fmt="#,##0")
    b.section(ws, "Stress-strain curves")
    b.note(ws, "Concrete: 0.446 fck, parabola up to a strain of 0.002, then constant up to 0.0035 (IS 456 38.1 and Fig. 21). Steel: 200,000 MPa up to 0.87 fy, then constant. "
               "Edge strain 0.0035 while the neutral axis is inside the section; 0.002 at 3D/7 from the compressed edge when the whole section is compressed (IS 456 39.1). Concrete displaced by bars is deducted.")
    b.section(ws, "Curves (compression positive)")
    top = b.next_row[ws.title]
    from openpyxl.utils import get_column_letter as col
    for i in range(8, 30):
        ws.column_dimensions[col(i)].width = 11
    for j, (size, t) in enumerate(SIZES.items()):
        c = [dict(key="k", head=f"{size}: c/D", fmt="0.000"), dict(key="c", head="Neutral axis c", unit="mm", fmt="0.0", formula=f"=[k]*{{B{t}}}"),
             dict(key="e", head="Edge strain", fmt="0.00000", formula=f"=IF([k]<=1,0.0035,0.002*[c]/([c]-3*{{B{t}}}/7))"),
             dict(key="C", head="Concrete force", unit="kN", fmt="#,##0", formula=f"=0.446*{{fck}}*{{B{t}}}^2/1000*IF([k]<=1,[k]*17/21,1-4/21*(4/(7*[k]-3))^2)"),
             dict(key="x", head="Its distance from the edge", unit="mm", fmt="0.0", formula=f"={{B{t}}}*IF([k]<=1,[k]*99/238,(0.5-8/49*(4/(7*[k]-3))^2)/(1-4/21*(4/(7*[k]-3))^2))"),
             dict(key="N", head="N", unit="kN", fmt="#,##0"), dict(key="M", head="M", unit="kN m", fmt="#,##0")]
        rows = "ROW($1:$10)"
        pos = f"({{dc{t}}}+({rows}-1)*({{B{t}}}-2*{{dc{t}}})/({{m{t}}}-1))"
        area = f"(({rows}<={{m{t}}})*(2+({{m{t}}}-2)*(({rows}=1)+({rows}={{m{t}}})))*PI()/4*{{ph{t}}}^2)"
        eps = f"([e]*([c]-{pos})/MAX([c],0.001))"
        steel = f"((ABS({eps})*{{Es}}<={{fyd}})*{eps}*{{Es}}+(ABS({eps})*{{Es}}>{{fyd}})*SIGN({eps})*{{fyd}})"
        conc = f"(0.446*{{fck}}*(({eps}>0)*({eps}<0.002)*(1-(1-{eps}/0.002)^2)+({eps}>=0.002)))"
        c[5]["formula"] = f"=[C]+SUMPRODUCT({area}*({steel}-{conc}))/1000"
        c[6]["formula"] = f"=([C]*({{B{t}}}/2-[x])+SUMPRODUCT({area}*({steel}-{conc})*({{B{t}}}/2-{pos}))/1000)/1000"
        b.table(ws, f"Curve{t}", c, [dict(k=k) for k in AXIS_RATIOS], top=top, start=1 + 8 * j, filters=False)
    ws.column_dimensions["A"].width = 44
    sheet = ws.title
    row = b.next_row[sheet] + 1
    for j, (size, t) in enumerate(SIZES.items()):
        _, let, f, l_ = b.tables[f"Curve{t}"]
        b.scatter(ws, f"{'A' if j == 0 else 'F'}{row}", f"Column {size}: design curve", "Moment (kN m)", "Axial force (kN, compression +)", [("Design strength", (sheet, let["M"], f, l_), (sheet, let["N"], f, l_), "line")])


def beams_at_columns(d):
    """Beam groups that frame into each column from the left/right in X and Y."""
    found = {}
    for r in d["Beam_Spans"]:
        if int(r["storey"]) != 1:
            continue
        group = f"B{r['direction']}{'W' if 'WALL' in (r['support_i'], r['support_j']) else 'F'}"
        for end, side in (("from_m", "R"), ("to_m", "L")):
            place = (r[end], r["line_m"]) if r["direction"] == "X" else (r["line_m"], r[end])
            found.setdefault(place, {})[r["direction"] + side] = group
    return found


def columns(b, d):
    ws = b.sheet("Columns", "7b  Columns: axial force with biaxial bending, 450 columns", "Every column of every storey, seven load states, capacity by interpolation on the curves of sheet Column_PM.", columns=[("", 9)] * 60, tab="F47230")
    frames = beams_at_columns(d)
    rows = []
    for r in d["Columns"]:
        side = frames.get((r["x_m"], r["y_m"]), {})
        rows.append(dict(r, storey=int(r["storey"]), size_mm=int(r["size_mm"]), key=f"{r['x_m']:g}|{r['y_m']:g}|{int(r['storey'])}", **{k: side.get(k, "-") for k in ("XL", "XR", "YL", "YR")}))
    c = [dict(key="key", head="Column", width=11), dict(key="storey", head="Storey", fmt="0"), dict(key="x_m", head="x", unit="m", fmt="0"), dict(key="y_m", head="y", unit="m", fmt="0"), dict(key="size_mm", head="Side", unit="mm", fmt="0")]
    for p, head, unit in (("N", "N", "kN"), ("MX", "M, sway X", "kN m"), ("MY", "M, sway Y", "kN m"), ("VX", "V, sway X", "kN"), ("VY", "V, sway Y", "kN")):
        c += raw(p, head, unit, fmt="#,##0")
    pick = lambda name: "IF([size_mm]=1100,{" + name + "A},{" + name + "B})"                                              # noqa: E731
    cap = lambda n: f"IF([size_mm]=1100,{interpolate(n, 'CurveA')},{interpolate(n, 'CurveB')})"                           # noqa: E731
    def use(n, m, mx, my):                                                                                                   # noqa: E306
        a = f"MAX(1,MIN(2,2/3+5/3*{n}/{pick('Puz')}))"
        return f"=({mx}/{m})^{a}+({my}/{m})^{a}"
    c += [dict(key="N0", head="N gravity", unit="kN", fmt="#,##0", formula="=-({gD1}*[N_D]+{gL1}*[N_L])"), dict(key="R0", head="M capacity", unit="kN m", fmt="#,##0", formula="=" + cap("[N0]")),
          dict(key="U0", head="Use, gravity", fmt="0.00", formula=use("[N0]", "[R0]", "ABS({gD1}*[MX_D]+{gL1}*[MX_L])", "ABS({gD1}*[MY_D]+{gL1}*[MY_L])"))]
    for load in ("EX", "EY", "ETH"):
        c += [dict(key=f"X{load}", head=f"M, sway X, with {load}", unit="kN m", fmt="#,##0", formula=f"=ABS([MX_D]+{{lam}}*[MX_L])+[MX_{load}]"),
              dict(key=f"Y{load}", head=f"M, sway Y, with {load}", unit="kN m", fmt="#,##0", formula=f"=ABS([MY_D]+{{lam}}*[MY_L])+[MY_{load}]")]
    for load, sense in STATES:
        k = load + sense
        axial = f"=-([N_D]+{{lam}}*[N_L])+[N_{load}]" if sense == "C" else f"=-{{gD3}}*[N_D]-[N_{load}]"
        c += [dict(key=f"N{k}", head=f"N {'largest' if sense == 'C' else 'least'}, {load}", unit="kN", fmt="#,##0", formula=axial), dict(key=f"R{k}", head="M capacity", unit="kN m", fmt="#,##0", formula="=" + cap(f"[N{k}]")),
              dict(key=f"U{k}", head=f"Use {load}{'+' if sense == 'C' else '-'}", fmt="0.00", formula=use(f"[N{k}]", f"[R{k}]", f"[X{load}]", f"[Y{load}]"))]
    everything = ",".join(["[U0]"] + [f"[U{a}{s}]" for a, s in STATES])
    c += [dict(key="U", head="Largest use", fmt="0.00", formula=f"=MAX({everything})"),
          dict(key="ok", head="N and M", kind="check", check="Column axial force and biaxial bending", source=f"{IS} 39.1, 39.6", formula=f'=IF(AND([U]<=1,MAX([N0],[NEXC],[NEYC],[NETHC])<={pick("Pmax")}),"OK","CHECK")'),
          dict(key="Mc", head="Least M capacity with earthquake", unit="kN m", fmt="#,##0", formula="=MIN(" + ",".join(f"[R{a}{s}]" for a, s in STATES) + ")"),
          dict(key="fc", head="Largest axial stress / fck", fmt="0.00", formula="=MAX([NEXC],[NEYC],[NETHC])*1000/([size_mm]^2*{fck})")]
    c += [dict(key=k, head=f"Beam {k}", width=7) for k in ("XL", "XR", "YL", "YR")]
    b.table(ws, "Columns", c, rows, freeze=5)
    b.note(ws, "Axial forces of the model are positive in tension; the design columns N gravity, N largest and N least are positive in compression. Axial force and both moments are taken at their largest values together, although response spectrum peaks do not occur at one time, so the check is conservative. "
               "Both directions have the same capacity because the bars are symmetric.", width=24)


def column_shear(b, d):
    ws = b.sheet("Column_Joints", "7c  Columns: shear, confinement, joints and strong-column rule", "Capacity design from the bars of the beams that frame into each column.", columns=[("", 9)] * 60, tab="F47230")
    frames = beams_at_columns(d)
    rows = []
    for r in d["Columns"]:
        side = frames.get((r["x_m"], r["y_m"]), {})
        rows.append(dict(key=f"{r['x_m']:g}|{r['y_m']:g}|{int(r['storey'])}", up=f"{r['x_m']:g}|{r['y_m']:g}|{int(r['storey']) + 1}", storey=int(r["storey"]), size=int(r["size_mm"]), **{k: side.get(k, "-") for k in ("XL", "XR", "YL", "YR")}))
    pick = lambda name: "IF([size]=1100,{" + name + "A},{" + name + "B})"                                                  # noqa: E731
    col = lambda k: f"INDEX(<Columns.{k}>,[row])"                                                                             # noqa: E731
    beam = lambda side, k: f'IF([{side}]="-",0,INDEX(<BeamDesign.{k}>,MATCH([{side}]&"-"&TEXT([storey],"00"),<BeamDesign.mark>,0)))'   # noqa: E731
    c = [dict(key="key", head="Column", width=11), dict(key="storey", head="Storey", fmt="0"), dict(key="size", head="Side", unit="mm", fmt="0")]
    c += [dict(key=k, head=f"Beam {k}", width=7) for k in ("XL", "XR", "YL", "YR")]
    c += [dict(key="row", head="Row in Columns", fmt="0", formula="=MATCH([key],<Columns.key>,0)"), dict(key="up", head="Column above", width=11)]
    for a in "XY":
        ea = lambda p: f"MAX({col(f'V{p}_EX')},{col(f'V{p}_EY')},{col(f'V{p}_ETH')})"                                      # noqa: E731
        c += [dict(key=f"Va{a}", head=f"V analysis {a}", unit="kN", fmt="#,##0", formula=f"=MAX(ABS({{gD1}}*{col(f'V{a}_D')}+{{gL1}}*{col(f'V{a}_L')}),ABS({col(f'V{a}_D')}+{{lam}}*{col(f'V{a}_L')})+{ea(a)})"),
              dict(key=f"Mb{a}", head=f"Σ M beams {a}", unit="kN m", fmt="#,##0", formula=f"=MAX({beam(a + 'L', 'Mrt')}+{beam(a + 'R', 'Mrb')},{beam(a + 'L', 'Mrb')}+{beam(a + 'R', 'Mrt')})"),
              dict(key=f"Vh{a}", head=f"V at beam hinging {a}", unit="kN", fmt="#,##0", formula=f"=1.4*[Mb{a}]/({{h}}-{{bD}}/1000)"),
              dict(key=f"Vd{a}", head=f"Design shear {a}", unit="kN", fmt="#,##0", formula=f"=MAX([Va{a}],[Vh{a}])")]
    d_eff = f"([size]-{pick('dc')})"
    pt = f"MAX(0.15,50*{pick('rho')})"
    beta = f"MAX(1,0.8*MIN({{fck}},40)/(6.89*{pt}))"
    c += [dict(key="N", head="Least compression", unit="kN", fmt="#,##0", formula=f"=MIN({col('NEXT')},{col('NEYT')},{col('NETHT')})"),
          dict(key="tc", head="τc with axial force", unit="MPa", fmt="0.00", formula=f"=IF([N]<=0,0,MIN(1.5,1+3*[N]*1000/([size]^2*{{fck}}))*0.85*SQRT(0.8*MIN({{fck}},40))*(SQRT(1+5*{beta})-1)/(6*{beta}))"),
          dict(key="Vs", head="Strength of links", unit="kN", fmt="#,##0", formula=f"=0.87*{{fyv}}*{pick('lg')}*PI()/4*{pick('pl')}^2*{d_eff}/{pick('s')}/1000"),
          dict(key="Vr", head="Shear strength", unit="kN", fmt="#,##0", formula=f"=[Vs]+[tc]*[size]*{d_eff}/1000"),
          dict(key="uV", head="Use shear", fmt="0.00", formula="=MAX([VdX],[VdY])/[Vr]"),
          dict(key="okV", head="Shear", kind="check", check="Column shear, with hinges in the beams", source=f"{AA} 4.2.3, p. 66-67; {IS} 40.2.2, 40.4", formula=f'=IF(AND([uV]<=1,MAX([VdX],[VdY])*1000/([size]*{d_eff})<=4),"OK","CHECK")'),
          dict(key="lt", head="Leg spacing", unit="mm", fmt="0", formula=f"=([size]-2*{{cov_c}}-{pick('pl')})/({pick('lg')}-1)"),
          dict(key="Ash", head="Leg area needed", unit="mm²", fmt="0.0", formula=f"=MAX(0.18*([size]^2/([size]-2*{{cov_c}})^2-1),0.05)*{pick('s')}*[lt]*{{fck}}/{{fy}}"),
          dict(key="okC", head="Confinement", kind="check", check="Column confinement steel, spacing and legs", source=f"{AA} 4.3.1-4.3.3, p. 67-69",
               formula=f'=IF(AND(PI()/4*{pick("pl")}^2>=[Ash],{pick("s")}<=MIN([size]/4,8*{pick("ph")},100),[lt]<=300,{pick("pl")}>=8),"OK","CHECK")')]
    for a in "XY":
        c += [dict(key=f"SC{a}", head=f"Σ M columns {a}", unit="kN m", fmt="#,##0", formula=f"={col('Mc')}+IFERROR(INDEX(<Columns.Mc>,MATCH([up],<Columns.key>,0)),0)"),
              dict(key=f"Ra{a}", head=f"Column / beam {a}", fmt="0.00", formula=f"=IF([Mb{a}]=0,9.99,MIN(9.99,[SC{a}]/[Mb{a}]))")]
    c += [dict(key="okH", head="Strong column", kind="check", check="Column to beam moment ratio above 1.2", source=f"{AA} Eq. 4.4.4, p. 74 (not required at the roof)", formula='=IF([storey]=25,"N/A",IF(MIN([RaX],[RaY])>1.2,"OK","CHECK"))')]
    c += [dict(key="faces", head="Faces with beams", fmt="0", formula='=([XL]<>"-")+([XR]<>"-")+([YL]<>"-")+([YR]<>"-")'),
          dict(key="Vjc", head="Joint shear strength", unit="kN", fmt="#,##0", formula="=IF([faces]=4,1.5,IF([faces]=3,1.2,1))*MIN({bw},[size])*[size]*SQRT({fck})/1000")]
    for a in "XY":
        c += [dict(key=f"As{a}", head=f"Beam steel in tension {a}", unit="mm²", fmt="#,##0", formula=f"=MAX({beam(a + 'L', 'Atp')}+{beam(a + 'R', 'Abp')},{beam(a + 'L', 'Abp')}+{beam(a + 'R', 'Atp')})"),
              dict(key=f"Vj{a}", head=f"Joint shear {a}", unit="kN", fmt="#,##0", formula=f"=1.25*{{fy}}*[As{a}]/1000-1.4*[Mb{a}]/{{h}}")]
    c += [dict(key="Ajh", head="Joint links needed", unit="mm²", fmt="#,##0", formula="=MAX(0,MAX([VjX],[VjY])-[Vjc])*1000/{fy}"),
          dict(key="Ajp", head="Joint links provided", unit="mm²", fmt="#,##0", formula=f"=INT(({{bD}}-150)/{pick('s')}+1)*{pick('lg')}*PI()/4*{pick('pl')}^2"),
          dict(key="okJ", head="Joint", kind="check", check="Beam-column joint shear", source=f"{AA} 4.4.1, p. 70-72", formula='=IF([Ajp]>=[Ajh],"OK","CHECK")')]
    b.table(ws, "ColumnJoints", c, rows, freeze=2)
    for text in ("Shear at beam hinging: 1.4 Σ M of the beams / clear storey height (Annex A 4.2.3, p. 67; h_st is the clear storey height in the notation, p. 55). The clear height 3.0 m is used, which gives the larger shear.",
                 "Concrete share of the shear strength: IS 456 Table 19 by its formula, raised for axial compression by 1 + 3 Pu/(Ag fck) up to 1.5 (IS 456 40.2.2) and taken as zero when the column can be in tension.",
                 "Joint shear: 1.25 fy (top steel of one side + bottom steel of the other) - column shear (Eq. 4.4.1.2, p. 71). Strength 1.5, 1.2 or 1.0 b_j h_c √fck for beams on four, three or fewer faces (Eq. 4.4.1.1, p. 70) with b_j = min(b_b, b_c) = 600 mm (p. 71). "
                 "When the strength is exceeded, horizontal links carry the difference (Eq. 4.4.1.3, p. 72); the confinement links of the column continue through the joint.",
                 "Strong column: sum of the design moments of resistance of the columns above and below, at their least capacity with earthquake, against the beams (Eq. 4.4.4, p. 74)."):
        b.note(ws, text, width=26)


def column_example(b, d):
    ws = b.sheet("Column_Example", "7d  Column design, worked example step by step", "Choose a column (x|y|storey) in the yellow cell.", tab="F47230")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    get = lambda k, t="Columns": f"=INDEX(<{t}.{k}>,MATCH({{cx_key}},<{t}.key>,0))"                                        # noqa: E731
    b.section(ws, "Column and its actions")
    L("Column, x | y | storey", "", "0|6|1", "", "", "Sheet Columns", "Any of the 450 columns", name="cx_key", kind="edit")
    L("Side", "B", get("size_mm"), "mm", "", "Sheet Columns", "", name="cx_B", fmt="0")
    for k, label, unit in (("N_D", "Axial force, dead load", "kN"), ("N_L", "Axial force, live load", "kN"), ("N_EY", "Axial force, spectrum in Y", "kN"), ("MX_EY", "Moment for sway X, spectrum in Y", "kN m"), ("MY_EY", "Moment for sway Y, spectrum in Y", "kN m"),
                           ("MX_D", "Moment for sway X, dead load", "kN m"), ("MY_D", "Moment for sway Y, dead load", "kN m"), ("MX_L", "Moment for sway X, live load", "kN m"), ("MY_L", "Moment for sway Y, live load", "kN m")):
        L(label, k.replace("_", ","), get(k), unit, "", "Sheet Columns (tension positive)", "", name=f"cx_{k}", fmt="#,##0.0")
    pick = lambda name: "IF({cx_B}=1100,{" + name + "A},{" + name + "B})"                                                 # noqa: E731
    b.section(ws, "Combination D + λ L + EY, largest compression")
    L("Axial force", "Pu", "=-({cx_N_D}+{lam}*{cx_N_L})+{cx_N_EY}", "kN", "compression positive", f"{N} 3.6.1, p. 19", "", name="cx_P", fmt="#,##0")
    L("Moment, sway X", "Mux", "=ABS({cx_MX_D}+{lam}*{cx_MX_L})+{cx_MX_EY}", "kN m", "|D + λ L| + E", "", "", name="cx_Mx", fmt="#,##0")
    L("Moment, sway Y", "Muy", "=ABS({cx_MY_D}+{lam}*{cx_MY_L})+{cx_MY_EY}", "kN m", "|D + λ L| + E", "", "", name="cx_My", fmt="#,##0")
    L("Moment capacity at this axial force", "Mu1", f"=IF({{cx_B}}=1100,{interpolate('{cx_P}', 'CurveA')},{interpolate('{cx_P}', 'CurveB')})", "kN m", "interpolated on the curve", f"{IS} 39.1; sheet Column_PM", "Same in both directions", name="cx_R", fmt="#,##0")
    L("Load ratio", "Pu/Puz", f"={{cx_P}}/{pick('Puz')}", "-", "", f"{IS} 39.6", "", name="cx_r", fmt="0.000")
    L("Exponent", "αn", "=MAX(1,MIN(2,2/3+5/3*{cx_r}))", "-", "1 at 0.2, 2 at 0.8, linear between", f"{IS} 39.6", "", name="cx_a", fmt="0.000")
    L("Biaxial use", "", "=({cx_Mx}/{cx_R})^{cx_a}+({cx_My}/{cx_R})^{cx_a}", "-", "(Mux/Mux1)^αn + (Muy/Muy1)^αn ≤ 1", f"{IS} 39.6", "", name="cx_u", fmt="0.000")
    L("Biaxial bending", "", '=IF({cx_u}<=1,"OK","CHECK")', kind="check", source=f"{IS} 39.6")
    b.section(ws, "Shear, confinement and joint")
    for k, label, sym, unit, fmt, source in (("MbY", "Beam moments at the joint, sway Y", "Σ Mb", "kN m", "#,##0", "Sheet Beam_Design"), ("VhY", "Shear when the beams hinge", "1.4 Σ Mb/hst", "kN", "#,##0", f"{AA} 4.2.3, p. 66-67"),
                                           ("VaY", "Shear from the analysis", "Va", "kN", "#,##0", "Sheet Columns"), ("Vr", "Shear strength", "Vr", "kN", "#,##0", f"{IS} 40.4"), ("lt", "Spacing of the legs", "h", "mm", "0", f"{AA} 4.3.3, p. 68-69 (not above 300 mm)"),
                                           ("Ash", "Leg area needed", "Ash", "mm²", "0.0", f"{AA} Eq. 4.3.3, p. 68"), ("VjY", "Joint shear, sway Y", "Vjh", "kN", "#,##0", f"{AA} Eq. 4.4.1.2, p. 71"), ("Vjc", "Joint strength", "Vjc", "kN", "#,##0", f"{AA} Eq. 4.4.1.1, p. 70"),
                                           ("RaY", "Column to beam moment ratio, sway Y", "Σ Mc/Σ Mb", "-", "0.00", f"{AA} Eq. 4.4.4, p. 74")):
        L(label, sym, get(k, "ColumnJoints"), unit, "", source, "", name=f"cx_{k}", fmt=fmt)
    L("Length of the confined end", "l_o", "=MAX({cx_B},({h}*1000-{bD})/6,450)", "mm", "max(D, l_cl/6, 450)", f"{AA} 4.3.1, p. 67", "Links at 100 mm are proposed for the whole height", fmt="0")
    L("Links into the footing", "", 300, "mm", "", f"{AA} 4.3.4 (d) and Figure 4-9, p. 69-70", "Special confinement goes at least this far into the foundation")


# =========================================================================== walls and piers

WALL_TYPES = {"P1.1": "1W", "P3.1": "1W", "P1.2": "1F", "P1.3": "1F", "P3.2": "1F", "P3.3": "1F", "P2.1": "2W", "P2.2": "2F", "P2.3": "2F"}
PIER_KIND = {"P1": 1, "P3": 1, "P2": 2}
HORIZONTAL = ((20, 200), (20, 175), (20, 150), (20, 125), (25, 175), (25, 150), (25, 125), (25, 100))
PIER_AXIS_RATIOS = (0, .005, .01, .015, .02, .03, .04, .05, .06, .08, .1, .12, .15, .18, .22, .26, .3, .35, .4, .45, .5, .6, .7, .8, .9, 1, 1.2, 1.5, 3, 30)


def horizontal_steel(d):
    """Horizontal bars (diameter, spacing) that the shear of each wall type needs, storey by storey."""
    need = {}
    for r in d["Walls"]:
        kind = WALL_TYPES.get(r["set"])
        if not kind:
            continue
        ratio = 100 * 2 * rc.bar_area_mm2(1, 20) / (200 * 600)
        beta = max(.8 * 45 / (6.89 * ratio), 1)
        tc = .85 * math.sqrt(.8 * 45) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)
        for e in ("EX", "EY", "ETH"):
            tau = (abs(r["V_inplane_kN_D"] + .3 * r["V_inplane_kN_L"]) + r[f"V_inplane_kN_{e}"]) / (r["thickness_m"] * .8 * r["length_m"] * 1000)
            least = -.9 * r["N_kN_D"] - r[f"N_kN_{e}"]
            steel = max(.0025 * 600, (tau - (tc if least > 0 else 0)) * 600 / (.87 * 415))
            key = kind, int(r["storey"])
            need[key] = max(need.get(key, 0), steel)
    out = {}
    for (kind, storey), steel in need.items():
        out[kind, storey] = next(((dia, s) for dia, s in HORIZONTAL if 2 * rc.bar_area_mm2(1, dia) / s >= steel), HORIZONTAL[-1])
    return out


def wall_bars(b, d):
    ws = b.sheet("Wall_Bars", "8a  Walls: reinforcement layout", "Vertical steel in three zones and horizontal steel per storey. All yellow cells may be changed; every wall check follows.", tab="6A4CE2")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Geometry of the piers (true outline, model centreline in brackets)")
    L("Web length, outside to outside", "Lw", 6600, "mm", "6.0 m between centrelines + 0.6 m", MODEL, "Piers P1, P2 and P3", name="Lw")
    L("Flange length of P1 and P3", "Lf1", 2300, "mm", "2.0 m + 0.3 m", MODEL, "Channel section open to the door opening", name="Lf1")
    L("Flange length of P2", "Lf2", 4000, "mm", "4.0 m", MODEL, "I section between two openings", name="Lf2")
    L("Length of the boundary zone at each web end", "Lc", 1400, "mm", "at least 0.2 Lw = 1,320 mm", f"{AA} 5.3 (c), p. 78. " + CHOICE, "Zone with concentrated bars and closed links", name="Lc", kind="edit")
    L("Boundary zone long enough", "", '=IF({Lc}>=0.2*{Lw},"OK","CHECK")', kind="check", source=f"{AA} 5.3, p. 78")
    L("Wall thickness of coupled walls", "", '=IF({tw}>=300,"OK","CHECK")', kind="check", source=f"{AA} 5.1, p. 76 (at least 300 mm)")
    L("Length to thickness of the web", "", '=IF({Lw}/{tw}>=4,"OK","CHECK")', kind="check", source=f"{AA} 5.1, p. 76 (at least 4)", why="The 2.3 m flanges are parts of a flanged wall, not walls of their own")
    b.section(ws, "Web steel, both faces (supplied project detail)")
    L("Vertical bars", "φ", 20, "mm", "", "definitions.py WALL_REINFORCEMENT_LAYOUT: 20 mm at 200 mm, two curtains, user supplied", "", name="wv", kind="edit")
    L("Vertical spacing", "s", 200, "mm", "", "same", "", name="ws_", kind="edit")
    L("Web ratio", "ρw", "=2*PI()/4*{wv}^2/({ws_}*{tw})", "-", "two curtains", "", "", name="rw", fmt="0.00%")
    L("Web ratio, spacing and diameter", "", '=IF(AND({rw}>=0.0025,{ws_}<=MIN({Lw}/5,3*{tw},450),{wv}<={tw}/10),"OK","CHECK")', kind="check", source=f"{AA} 5.1, p. 76")
    b.section(ws, "Closed links in the boundary zones")
    L("Link diameter", "φl", 12, "mm", "", CHOICE, "", name="bl_d", kind="edit")
    L("Link spacing", "s", 100, "mm", "", CHOICE, "", name="bl_s", kind="edit")
    L("Largest distance of held bars", "h", 200, "mm", "", CHOICE, "", name="bl_h", kind="edit")
    L("Leg area needed", "Ash", "=0.05*{bl_s}*{bl_h}*{fck}/{fy}", "mm²", "0.05 s h fck/fy", f"{AA} Eq. 4.3.3, p. 68, referred to by 5.3, p. 78", "", name="bl_A", fmt="0.0")
    L("Boundary confinement", "", '=IF(AND(PI()/4*{bl_d}^2>={bl_A},{bl_s}<=100,{bl_h}<=300),"OK","CHECK")', kind="check", source=f"{AA} 4.3, 5.3, p. 67-69, 78")
    b.section(ws, "Boundary (corner) and flange bars of the three zones")
    zones = {("1", "A"): (26, 32, 32, 32), ("1", "B"): (16, 32, 20, 32), ("1", "C"): (16, 28, 20, 25), ("2", "A"): (32, 32, 38, 32), ("2", "B"): (22, 32, 40, 25), ("2", "C"): (16, 32, 32, 25)}
    for (kind, zone), (nc, dc, nf, df) in zones.items():
        pier = "P1 and P3" if kind == "1" else "P2"
        t = kind + zone
        L(f"{pier}, zone {zone}: bars in each boundary zone", "n", nc, "-", "", CHOICE, "", name=f"nc{t}", kind="edit")
        L(f"{pier}, zone {zone}: their diameter", "φ", dc, "mm", "", CHOICE, "", name=f"dc{t}", kind="edit")
        L(f"{pier}, zone {zone}: bars in the rest of each flange", "n", nf, "-", "", CHOICE, "", name=f"nf{t}", kind="edit")
        L(f"{pier}, zone {zone}: their diameter", "φ", df, "mm", "", CHOICE, "", name=f"df{t}", kind="edit")
        L("Boundary ratio", "ρc", f"={{nc{t}}}*PI()/4*{{dc{t}}}^2/({{Lc}}*{{tw}})", "-", "", "", "", name=f"rc{t}", fmt="0.00%")
        L("Flange ratio", "ρf", f"={{nf{t}}}*PI()/4*{{df{t}}}^2/(({{Lf{kind}}}-{{tw}})*{{tw}})", "-", "", "", "", name=f"rf{t}", fmt="0.00%")
        L("Ratios between 0.8 % and 4 % (flange at least 0.25 %)", "", f'=IF(AND({{rc{t}}}>=0.008,{{rc{t}}}<=0.04,{{rf{t}}}>=0.0025,{{rf{t}}}<=0.04,{{dc{t}}}<={{tw}}/10),"OK","CHECK")', kind="check", source=f"{AA} 5.1, 5.3 (d), p. 76, 78")
    b.section(ws, "Zones and horizontal bars by storey (two curtains)")
    bars = horizontal_steel(d)
    rows = []
    for s in range(1, 26):
        zone = "A" if s <= 3 else "B" if s <= 7 or 21 <= s <= 23 else "C"
        rows.append(dict(storey=s, z1=zone, z2=zone, **{f"{k}{t}": bars[t, s][i] for t in ("1W", "1F", "2W", "2F") for i, k in enumerate(("d", "s"))}))
    names = {"1W": "P1/P3 web", "1F": "P1/P3 flange", "2W": "P2 web", "2F": "P2 flange"}
    c = [dict(key="storey", head="Storey", fmt="0"), dict(key="z1", head="Zone of P1/P3", kind="edit"), dict(key="z2", head="Zone of P2", kind="edit")]
    for t, text in names.items():
        c += [dict(key=f"d{t}", head=f"{text}: horizontal bar", unit="mm", fmt="0", kind="edit"), dict(key=f"s{t}", head=f"{text}: spacing", unit="mm", fmt="0", kind="edit")]
    for i in "HIJK":
        ws.column_dimensions[i].width = 13
    b.table(ws, "WallBars", c, rows, filters=False)
    b.note(ws, "Zone A is the base (storeys 1-3), zone B follows it and returns at storeys 21-23, where the outrigger and belt trusses push their forces into the core. Bars of a lower zone continue one development length into the next one (IS 456 26.2.1; splices NBC 105:2025 Annex A 4.5, p. 74-75).")


def wall_lines(b, d):
    ws = b.sheet("Wall_Lines", "8b  Walls: shear and construction joints, 9 wall lines, 25 storeys, two cuts", "In-plane shear of every wall line with the concrete share, horizontal steel and the vertical steel that crosses a construction joint.", columns=[("", 9)] * 60, tab="6A4CE2")
    rows = [dict(r, storey=int(r["storey"]), type=WALL_TYPES[r["set"]], mark=f"{r['set']}|{int(r['storey'])}|{r['cut'][0]}") for r in d["Walls"] if r["set"] in WALL_TYPES]
    zone = 'IF(LEFT([type],1)="1",INDEX(<WallBars.z1>,[storey]),INDEX(<WallBars.z2>,[storey]))'
    by_zone = lambda name: ("IF(LEFT([type],1)=\"1\",CHOOSE(CODE([zone])-64,{" + name + "1A},{" + name + "1B},{" + name + "1C}),CHOOSE(CODE([zone])-64,{" + name + "2A},{" + name + "2B},{" + name + "2C}))")   # noqa: E731
    bar = lambda k: 'IF([type]="1W",INDEX(<WallBars.' + k + '1W>,[storey]),IF([type]="1F",INDEX(<WallBars.' + k + '1F>,[storey]),IF([type]="2W",INDEX(<WallBars.' + k + '2W>,[storey]),INDEX(<WallBars.' + k + '2F>,[storey]))))'   # noqa: E731
    c = [dict(key="mark", head="Line | storey | cut", width=12), dict(key="set", head="Wall line"), dict(key="type", head="Type"), dict(key="storey", head="Storey", fmt="0"), dict(key="cut", head="Cut"), dict(key="axis", head="Along"), dict(key="length_m", head="Length", unit="m", fmt="0.0"), dict(key="thickness_m", head="Thickness", unit="m", fmt="0.0")]
    c += raw("N_kN", "N", "kN", fmt="#,##0") + raw("V_inplane_kN", "V", "kN", fmt="#,##0")
    c += [dict(key="zone", head="Zone", formula="=" + zone), dict(key="hd", head="Horizontal bar", unit="mm", fmt="0", formula="=" + bar("d")), dict(key="hs", head="Spacing", unit="mm", fmt="0", formula="=" + bar("s")),
          dict(key="pv", head="Vertical ratio, middle", fmt="0.00%", formula=f'=IF(RIGHT([type],1)="W",{{rw}},{by_zone("rf")})'),
          dict(key="pt", head="Vertical ratio, whole line", fmt="0.00%", formula=f'=IF(RIGHT([type],1)="W",(2*{{Lc}}*{by_zone("rc")}+({{Lw}}-2*{{Lc}})*{{rw}})/{{Lw}},({{tw}}*{by_zone("rc")}+(IF([type]="1F",{{Lf1}},{{Lf2}})-{{tw}})*{by_zone("rf")})/IF([type]="1F",{{Lf1}},{{Lf2}}))'),
          dict(key="be", head="β", fmt="0.00", formula="=MAX(1,0.8*{fck}/(6.89*100*[pv]))"), dict(key="tc", head="τc", unit="MPa", fmt="0.000", formula="=0.85*SQRT(0.8*{fck})*(SQRT(1+5*[be])-1)/(6*[be])")]
    for e in ("EX", "EY", "ETH"):
        c += [dict(key=f"N{e}", head=f"Least N, {e}", unit="kN", fmt="#,##0", formula=f"=-{{gD3}}*[N_kN_D]-[N_kN_{e}]"),
              dict(key=f"t{e}", head=f"τv, {e}", unit="MPa", fmt="0.00", formula=f"=MAX(ABS({{gD1}}*[V_inplane_kN_D]+{{gL1}}*[V_inplane_kN_L]),ABS([V_inplane_kN_D]+{{lam}}*[V_inplane_kN_L])+[V_inplane_kN_{e}])/([thickness_m]*0.8*[length_m]*1000)"),
              dict(key=f"A{e}", head=f"Horizontal steel, {e}", unit="mm²/m", fmt="#,##0", formula=f"=MAX(0,[t{e}]-IF([N{e}]>0,[tc],0))*[thickness_m]*10^6/(0.87*{{fyv}})"),
              dict(key=f"J{e}", head=f"Joint steel ratio, {e}", fmt="0.00%", formula=f"=MAX(0,0.92/{{fy}}*([t{e}]-[N{e}]/([thickness_m]*[length_m]*1000)))")]
    c += [dict(key="tau", head="Largest τv", unit="MPa", fmt="0.00", formula="=MAX([tEX],[tEY],[tETH])"),
          dict(key="Ah", head="Horizontal steel needed", unit="mm²/m", fmt="#,##0", formula="=MAX(0.0025*[thickness_m]*10^6,[AEX],[AEY],[AETH])"), dict(key="Ap", head="Provided", unit="mm²/m", fmt="#,##0", formula="=2*PI()/4*[hd]^2*1000/[hs]"),
          dict(key="uS", head="Use shear steel", fmt="0.00", formula="=[Ah]/[Ap]"),
          dict(key="okS", head="Shear", kind="check", check="Wall shear and horizontal steel", source=f"{AA} 5.2, p. 76-77 (limit 0.62 √fck)", formula='=IF(AND([uS]<=1,[tau]<=0.62*SQRT({fck}),[hs]<=MIN([length_m]*200,450),[hd]<={tw}/10),"OK","CHECK")'),
          dict(key="Jn", head="Joint steel needed", fmt="0.00%", formula="=MAX(0.0025,[JEX],[JEY],[JETH])"),
          dict(key="okJ", head="Construction joint", kind="check", check="Vertical steel across construction joints", source=f"{AA} Eq. 5.7, p. 80", formula='=IF([pt]>=[Jn],"OK","CHECK")')]
    b.table(ws, "WallLines", c, rows, freeze=4)
    for text in ("τv = Vu/(t 0.8 L). τc = 0.85 √(0.8 fck) (√(1+5β)-1)/(6β), β = 0.8 fck/(6.89 pt) (Annex A Eq. 5.2.1-5.2.2, p. 77). The concrete share is not counted when the wall line can be in net tension under the same earthquake (design judgement, on the safe side).",
                 "Horizontal steel = (τv - τc) t / (0.87 fyv) (Eq. 5.2.4, p. 77) with fyv = 415 MPa, the limit that IS 456 40.4 sets for shear steel. At least 0.25 % (5.1, p. 76).",
                 "Construction joint: vertical steel ratio at least 0.92/fy (τv - Pu/Ag) (Eq. 5.7, p. 80); a wall line in tension needs more."):
        b.note(ws, text, width=24)


def pier_curves(b, d):
    ws = b.sheet("Pier_PM", "8c  Piers: axial force-moment curves of the flanged sections", "The piers P1 = P3 (channel) and P2 (I shape) are designed as whole sections. Strips of 100 mm, strain compatibility as for the columns.", columns=[("", 11)] * 36, tab="6A4CE2")
    b.note(ws, "Axis X: bending about the global X axis (earthquake in Y). Axis Y: bending about the global Y axis (earthquake in X); the channel has a different strength in each sense, so both are listed. "
               "Moments refer to the centroid line of the model (x = 6.4 m for P1, 12.0 m for P2, 17.6 m for P3).", width=24)
    top = b.next_row[ws.title] + 1
    start = 1
    for kind, L_, ref in (("1", "{Lf1}", 700), ("2", "{Lf2}", 2000)):
        x0 = 300 if kind == "1" else 2000
        for axis in "XY":
            length = 6600 if axis == "X" else (2300 if kind == "1" else 4000)
            pier = "P1/P3" if kind == "1" else "P2"
            if axis == "X":
                corner = "IF(OR([y]<{Lc},[y]>{Lw}-{Lc}),{tw},0)*100"
                area = (f"={{tw}}*100-[ac]", "=" + corner, f"=IF(OR([y]<{{tw}},[y]>{{Lw}}-{{tw}}),{L_}-{{tw}},0)*100")
            else:
                web = f"ABS([y]-{x0})<{{tw}}/2"
                area = (f"=IF({web},({{Lw}}-2*{{Lc}})*100,0)", f"=IF({web},2*{{Lc}}*100,0)", f"=IF({web},0,2*{{tw}}*100)")
            c = [dict(key="y", head=f"{pier} axis {axis}: strip centre", unit="mm", fmt="0"), dict(key="aw", head="Web area", unit="mm²", fmt="#,##0", formula=area[0]), dict(key="ac", head="Boundary area", unit="mm²", fmt="#,##0", formula=area[1]),
                 dict(key="af", head="Flange area", unit="mm²", fmt="#,##0", formula=area[2])]
            b.table(ws, f"Strip{kind}{axis}", c, [dict(y=y) for y in range(50, length, 100)], top=top, start=start, filters=False)
            start += 5
    curves = []
    for kind in "12":
        for zone in "ABC":
            for axis, sense in (("X", 1), ("Y", 1), ("Y", -1)) if kind == "1" else (("X", 1), ("Y", 1)):
                curves.append((kind, zone, axis, sense))
    top = top + 72
    b.next_row[ws.title] = top - 1
    ws.cell(top - 1, 1, "Curves: axial force N (kN, compression positive) and moment M (kN m) for each neutral axis depth c, as a fraction of the section depth").font = ws["A2"].font.copy()
    c = [dict(key="k", head="c / depth", fmt="0.000", width=11)]
    force, moment = [], []
    for j, (kind, zone, axis, sense) in enumerate(curves, 1):
        t, table = kind + zone, f"Strip{kind}{axis}"
        depth = "{Lw}" if axis == "X" else "{Lf" + kind + "}"
        ref = f"{depth}/2" if axis == "X" or kind == "2" else "700"
        y = f"<{table}.y>" if sense > 0 else f"({depth}-<{table}.y>)"
        ref = ref if sense > 0 else f"({depth}-{ref})"
        eps = f"(IF([k]<=1,0.0035,0.002*[k]/([k]-3/7))*(1-{y}/(MAX([k],0.000001)*{depth})))"
        As = f"({{rw}}*<{table}.aw>+{{rc{t}}}*<{table}.ac>+{{rf{t}}}*<{table}.af>)"
        Ac = f"(<{table}.aw>+<{table}.ac>+<{table}.af>)"
        steel = f"((ABS({eps})*{{Es}}<={{fyd}})*{eps}*{{Es}}+(ABS({eps})*{{Es}}>{{fyd}})*SIGN({eps})*{{fyd}})"
        conc = f"(0.446*{{fck}}*(({eps}>0)*({eps}<0.002)*(1-(1-{eps}/0.002)^2)+({eps}>=0.002)))"
        total = f"({As}*{steel}+({Ac}-{As})*{conc})"
        name = f"{'P1/P3' if kind == '1' else 'P2'} {zone} {axis}{'' if kind == '2' or axis == 'X' else '+' if sense > 0 else '-'}"
        force.append(dict(key=f"N{j}", head=f"N {name}", unit="kN", fmt="#,##0", width=11, formula=f"=SUMPRODUCT({total})/1000"))
        moment.append(dict(key=f"M{j}", head=f"M {name}", unit="kN m", fmt="#,##0", width=11, formula=f"=SUMPRODUCT({total}*({ref}-{y}))/1000000"))
    b.table(ws, "PierCurves", c + force + moment, [dict(k=k) for k in PIER_AXIS_RATIOS], top=top, filters=False)
    row = b.next_row[ws.title] + 1
    sheet, let, f, l_ = b.tables["PierCurves"]
    for i, (title, picks) in enumerate((("P1 and P3, earthquake in Y (axis X)", (1, 4, 7)), ("P2, earthquake in Y (axis X)", (10, 12, 14)), ("P1 and P3, earthquake in X (axis Y, weaker sense)", (3, 6, 9)))):
        b.scatter(ws, f"{'AIQ'[i]}{row}", title, "Moment (kN m)", "Axial force (kN, compression +)", [(f"Zone {z}", (sheet, let[f"M{j}"], f, l_), (sheet, let[f"N{j}"], f, l_), "line") for z, j in zip("ABC", picks)])


def pier_capacity(n, j):
    """Interpolated capacity of curve number ``j`` at axial force ``n``."""
    N_, M_ = "<PierCurves.N1:N15>", "<PierCurves.M1:M15>"
    i = f"MATCH({n},INDEX({N_},0,{j}),1)"
    return f"IFERROR(MAX(0.001,INDEX({M_},{i},{j})+({n}-INDEX({N_},{i},{j}))*(INDEX({M_},{i}+1,{j})-INDEX({M_},{i},{j}))/(INDEX({N_},{i}+1,{j})-INDEX({N_},{i},{j}))),0.001)"


def piers(b, d):
    ws = b.sheet("Piers", "8d  Piers: axial force with bending in both directions, boundary elements", "Three piers, 25 storeys, two cuts. Response spectrum combinations and the simultaneous states of the time history.", columns=[("", 10)] * 90, tab="6A4CE2")
    states = {}
    for r in d["Wall_States"]:
        states.setdefault((r["set"], int(r["storey"]), r["cut"]), {})[r["state"]] = r
    names = ("N_MAX", "N_MIN", "M_X", "M_Y")
    rows = []
    for r in d["Walls"]:
        if r["kind"] != "PIER":
            continue
        mine = states[r["set"], int(r["storey"]), r["cut"]]
        extra = {f"{p}S{i}": mine[s][k] for i, s in enumerate(names, 1) for p, k in (("n", "N_kN"), ("x", "M_X_kNm"), ("y", "M_Y_kNm"))}
        rows.append(dict(r, storey=int(r["storey"]), kind=PIER_KIND[r["set"]], key=f"{r['set']}|{int(r['storey'])}|{r['cut'][0]}", **extra))
    c = [dict(key="key", head="Pier | storey | cut", width=12), dict(key="set", head="Pier"), dict(key="kind", head="Kind", fmt="0"), dict(key="storey", head="Storey", fmt="0"), dict(key="cut", head="Cut")]
    loads_ = ("D", "L", "EX", "EY")
    c += raw("N_kN", "N", "kN", fmt="#,##0", loads=loads_) + raw("M_X_kNm", "M about X", "kN m", fmt="#,##0", loads=loads_) + raw("M_Y_kNm", "M about Y", "kN m", fmt="#,##0", loads=loads_)
    text = {1: "N largest tension", 2: "N largest compression", 3: "M about X largest", 4: "M about Y largest"}
    for i in range(1, 5):
        c += [dict(key=f"nS{i}", head=f"LTHA state {i} ({text[i]}): N", unit="kN", fmt="#,##0", width=13), dict(key=f"xS{i}", head=f"State {i}: M about X", unit="kN m", fmt="#,##0"), dict(key=f"yS{i}", head=f"State {i}: M about Y", unit="kN m", fmt="#,##0")]
    c += [dict(key="zone", head="Zone", formula="=IF([kind]=1,INDEX(<WallBars.z1>,[storey]),INDEX(<WallBars.z2>,[storey]))"),
          dict(key="j", head="Curve number, axis X", fmt="0", formula="=IF([kind]=1,3*(CODE([zone])-65)+1,2*(CODE([zone])-65)+10)")]
    checks = [("G", "-({gD1}*[N_kN_D]+{gL1}*[N_kN_L])", "ABS({gD1}*[M_X_kNm_D]+{gL1}*[M_X_kNm_L])", "ABS({gD1}*[M_Y_kNm_D]+{gL1}*[M_Y_kNm_L])", "gravity")]
    for e in ("EX", "EY"):
        mx, my = (f"ABS([{m}_D]+{{lam}}*[{m}_L])+[{m}_{e}]" for m in ("M_X_kNm", "M_Y_kNm"))
        checks += [(f"{e}C", f"-([N_kN_D]+{{lam}}*[N_kN_L])+[N_kN_{e}]", mx, my, f"{e}, most compression"), (f"{e}T", f"-{{gD3}}*[N_kN_D]-[N_kN_{e}]", mx, my, f"{e}, least compression")]
    checks += [(f"S{i}", f"-[nS{i}]", f"ABS([xS{i}])", f"ABS([yS{i}])", f"LTHA state {i}") for i in range(1, 5)]
    for k, n, mx, my, label in checks:
        c += [dict(key=f"N{k}", head=f"N, {label}", unit="kN", fmt="#,##0", formula="=" + n), dict(key=f"A{k}", head="M about X", unit="kN m", fmt="#,##0", formula="=" + mx), dict(key=f"B{k}", head="M about Y", unit="kN m", fmt="#,##0", formula="=" + my),
              dict(key=f"P{k}", head="Capacity X", unit="kN m", fmt="#,##0", formula="=" + pier_capacity(f"[N{k}]", "[j]")),
              dict(key=f"Q{k}", head="Capacity Y", unit="kN m", fmt="#,##0", formula=f"=IF([kind]=1,MIN({pier_capacity(f'[N{k}]', '([j]+1)')},{pier_capacity(f'[N{k}]', '([j]+2)')}),{pier_capacity(f'[N{k}]', '([j]+1)')})"),
              dict(key=f"U{k}", head=f"Use, {label}", fmt="0.00", formula=f"=[A{k}]/[P{k}]+[B{k}]/[Q{k}]")]
    keys = [k for k, *_ in checks]
    c += [dict(key="U", head="Largest use", fmt="0.00", formula="=MAX(" + ",".join(f"[U{k}]" for k in keys) + ")"),
          dict(key="ok", head="N and M", kind="check", check="Pier axial force and bending", source=f"{IS} 38.1, 39.1, 39.6; {AA} 5.4, p. 78", formula='=IF([U]<=1,"OK","CHECK")'),
          dict(key="sg", head="Largest elastic compression", unit="MPa", fmt="0.0", formula="=MAX(" + ",".join(f"[N{k}]/IF([kind]=1,{{A1}},{{A2}})/1000+[A{k}]/IF([kind]=1,{{ZX1}},{{ZX2}})/1000+[B{k}]/IF([kind]=1,{{ZY1}},{{ZY2}})/1000" for k in keys) + ")"),
          dict(key="bd", head="Boundary element", formula='=IF([sg]>0.15*{fck},"YES","NO")'),
          dict(key="Rb", head="Boundary zone as short column", unit="kN", fmt="#,##0", formula="=(0.4*{fck}*({Lc}*{tw}-[Ab])+0.67*{fy}*[Ab])/1000"),
          dict(key="Ab", head="Its steel", unit="mm²", fmt="#,##0", formula='={Lc}*{tw}*IF([kind]=1,CHOOSE(CODE([zone])-64,{rc1A},{rc1B},{rc1C}),CHOOSE(CODE([zone])-64,{rc2A},{rc2B},{rc2C}))'),
          dict(key="uB", head="Use of the boundary zone", fmt="0.00", formula="=[sg]*{Lc}*{tw}/1000/[Rb]"),
          dict(key="okB", head="Boundary zone", kind="check", check="Boundary zone as a short column", source=f"{AA} 5.3, p. 78", formula='=IF([uB]<=1,"OK","CHECK")')]
    b.section(ws, "Gross section properties (true outline)")
    row = b.next_row[ws.title]
    lines = (("Area P1", "A1", "=(2*{Lf1}*{tw}+({Lw}-2*{tw})*{tw})/10^6", "m²"), ("Area P2", "A2", "=(2*{Lf2}*{tw}+({Lw}-2*{tw})*{tw})/10^6", "m²"),
             ("Section modulus X, P1", "ZX1", "=({Lf1}*{Lw}^3-({Lf1}-{tw})*({Lw}-2*{tw})^3)/12/({Lw}/2)/10^9", "m³"), ("Section modulus X, P2", "ZX2", "=({Lf2}*{Lw}^3-({Lf2}-{tw})*({Lw}-2*{tw})^3)/12/({Lw}/2)/10^9", "m³"),
             ("Centroid of P1 from the outer face", "XB1", "=({Lw}*{tw}*{tw}/2+2*({Lf1}-{tw})*{tw}*({tw}+({Lf1}-{tw})/2))/({A1}*10^6)/1000", "m"),
             ("Section modulus Y, P1", "ZY1", "=({Lw}*{tw}^3/12+{Lw}*{tw}*({XB1}*1000-{tw}/2)^2+2*{tw}*({Lf1}-{tw})^3/12+2*({Lf1}-{tw})*{tw}*({tw}+({Lf1}-{tw})/2-{XB1}*1000)^2)/({Lf1}-{XB1}*1000)/10^9", "m³"),
             ("Section modulus Y, P2", "ZY2", "=(2*{tw}*{Lf2}^3/12+({Lw}-2*{tw})*{tw}^3/12)/({Lf2}/2)/10^9", "m³"))
    from openpyxl.styles import Font
    for i, (label, name, formula, unit) in enumerate(lines):
        ws.cell(row + i, 1, label).font = Font(name="Arial", size=9)
        cell = ws.cell(row + i, 4)
        cell.number_format, cell.font = "0.000", Font(name="Arial", size=9)
        ws.cell(row + i, 5, unit).font = Font(name="Arial", size=9)
        b.names[name] = (ws.title, f"$D${row + i}")
        b.pending.append((ws, cell, formula, None, None))
    b.next_row[ws.title] = row + len(lines) + 1
    b.table(ws, "Piers", c, rows, freeze=5)
    for note in ("Use = M about X / capacity + M about Y / capacity at the same axial force. The straight sum is the lower limit (αn = 1) of IS 456 39.6 and is on the safe side. For the channel the weaker sense of axis Y counts.",
                 "Time history: peaks of N and M of one record do not occur together. The table therefore uses four simultaneous states (largest tension, largest compression, largest moment about X, largest moment about Y), each the mean of the eight pairs, earthquake part divided by Rμ, with 1.0 D + 0.3 L.",
                 "A boundary element is required where the elastic compression passes 0.2 fck and may stop below 0.15 fck (Annex A 5.3 (a), (b), p. 78). The table uses 0.15 fck for both."):
        b.note(ws, note, width=24)


def openings(b, d):
    ws = b.sheet("Openings", "8e  Wall openings: trimming steel and critical sections", "Four door openings of 2.0 × 2.3 m in every storey of the core.", tab="6A4CE2")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Opening")
    L("Clear width", "ln", 2000, "mm", "", MODEL, "Bays x = 8-10 m and 14-16 m in the wall lines y = 6 m and y = 12 m", name="ow")
    L("Clear height", "ho", 2300, "mm", "storey height - lintel depth 1.5 m", MODEL, "", name="oh")
    L("Share of openings in one 12 m wall line", "", "=2*{ow}*{oh}/(12000*{h}*1000)", "-", "", "", "The wall works as coupled piers, not as one solid wall", fmt="0.0%")
    b.section(ws, "Vertical trimming bars beside the opening")
    L("Bars cut by the opening", "", "=2*ROUNDUP({ow}/{ws_},0)", "-", "two curtains", f"{AA} 5.6 (c), p. 79", "", name="o_nv", fmt="0")
    L("Area cut", "", "={o_nv}*PI()/4*{wv}^2", "mm²", "", "", "", name="o_Av", fmt="#,##0")
    L("Needed on each side", "", "={o_Av}/2", "mm²", "half on each side", f"{AA} 5.6 (c), p. 79", "", name="o_Ah", fmt="#,##0")
    L("Trimming bars on each side", "n", 8, "-", "", CHOICE, "", name="o_n", kind="edit")
    L("Diameter", "φ", 25, "mm", "", CHOICE, "", name="o_d", kind="edit")
    L("Vertical trimmers", "", '=IF({o_n}*PI()/4*{o_d}^2>={o_Ah},"OK","CHECK")', kind="check", source=f"{AA} 5.6 (c), p. 79", why="They run over the whole storey height (5.6 (d), p. 79). In this building they are part of the flange and boundary bars of the piers and must not be counted twice")
    b.section(ws, "Horizontal trimming bars above and below")
    L("Horizontal bars cut", "", "=2*ROUNDUP({oh}/200,0)", "-", "two curtains at 200 mm", f"{AA} 5.6 (c), p. 79", "", name="o_nh", fmt="0")
    L("Needed above and below", "", "={o_nh}*PI()/4*20^2/2", "mm²", "half on each side", f"{AA} 5.6 (c), p. 79", "", name="o_Hh", fmt="#,##0")
    L("Bars above and below", "n", 8, "-", "", CHOICE, "", name="o_m", kind="edit")
    L("Diameter", "φ", 25, "mm", "", CHOICE, "", name="o_e", kind="edit")
    L("Horizontal trimmers", "", '=IF({o_m}*PI()/4*{o_e}^2>={o_Hh},"OK","CHECK")', kind="check", source=f"{AA} 5.6 (c), p. 79")
    L("Bond stress of deformed bars", "τbd", "=1.6*1.9", "MPa", "1.6 × 1.9 for M40 and above", f"{IS} 26.2.1.1", "", name="tbd", fmt="0.00")
    L("Development length", "Ld", "={fyd}*{o_e}/(4*{tbd})", "mm", "0.87 fy φ/(4 τbd)", f"{IS} 26.2.1; {AA} Table 4.3, p. 74 lists grades up to Fe 500 only", "Beyond both edges of the opening", name="o_Ld", fmt="#,##0")
    b.section(ws, "Critical sections")
    b.note(ws, "The horizontal planes through the openings are the critical shear planes (Annex A 5.6 (a), (b), p. 79). The wall lines of sheet Wall_Lines are cut exactly there: bottom and top of every storey, without the opening width. Their shear, horizontal steel and construction joints are checked in that sheet, the piers beside the openings in sheet Piers and the lintels above them in sheet Coupling_Beams.")


def wall_example(b, d):
    ws = b.sheet("Wall_Example", "8f  Wall design, worked example step by step", "Choose a wall line and a pier in the yellow cells. Every step shows the formula, the clause and the reason.", tab="6A4CE2")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Wall line and its actions")
    L("Wall line, storey and cut", "", "P2.1|2|B", "", "line|storey|B(ottom) or T(op)", "Sheet Wall_Lines", "The proposed line has the largest shear in the building", name="wx_mark", kind="edit")
    for name, sym, key, label, unit, fmt in (("wx_L", "L", "length_m", "Length between centrelines", "m", "0.0"), ("wx_t", "t", "thickness_m", "Thickness", "m", "0.0"), ("wx_VD", "VD", "V_inplane_kN_D", "Shear, dead load", "kN", "#,##0"), ("wx_VL", "VL", "V_inplane_kN_L", "Shear, live load", "kN", "#,##0"),
                                             ("wx_VEX", "", "V_inplane_kN_EX", "Shear, response spectrum X", "kN", "#,##0"), ("wx_VEY", "", "V_inplane_kN_EY", "Shear, response spectrum Y", "kN", "#,##0"), ("wx_VET", "", "V_inplane_kN_ETH", "Shear, time history / Rμ", "kN", "#,##0"),
                                             ("wx_N", "Pu", "NEY", "Least axial force with earthquake Y (compression positive)", "kN", "#,##0"), ("wx_pv", "pv", "pv", "Vertical steel ratio in the middle of the line", "-", "0.00%"), ("wx_pt", "pt", "pt", "Vertical steel ratio, whole line", "-", "0.00%"),
                                             ("wx_hd", "φ", "hd", "Horizontal bar, two curtains", "mm", "0"), ("wx_hs", "s", "hs", "Spacing", "mm", "0")):
        L(label, sym, lookup("WallLines", key, "wx_mark"), unit, "", "Sheet Wall_Lines", "", name=name, fmt=fmt)
    b.section(ws, "Shear")
    L("Design shear", "Vu", "=MAX({gD1}*ABS({wx_VD})+{gL1}*ABS({wx_VL}),ABS({wx_VD}+{lam}*{wx_VL})+MAX({wx_VEX},{wx_VEY},{wx_VET}))", "kN", "larger of 1.2 D + 1.5 L and D + λ L + E", f"{N} 3.6.1, p. 19", "", name="wx_V", fmt="#,##0")
    L("Effective depth", "dw", "=0.8*{wx_L}*1000", "mm", "0.8 Lw", f"{AA} 5.2, p. 77", "Lever arm of a rectangular wall with steel spread over its length", name="wx_d", fmt="#,##0")
    L("Shear stress", "τv", "={wx_V}*1000/({wx_t}*1000*{wx_d})", "MPa", "Vu/(tw dw)", f"{AA} Eq. 5.2.1, p. 77", "", name="wx_tv")
    L("Largest stress allowed", "τc,max", "=0.62*SQRT({fck})", "MPa", "0.62 √fck", f"{AA} Eq. 5.2.3, p. 77", "The web must not crush before the bars yield", name="wx_tm")
    L("Factor β", "β", "=MAX(1,0.8*{fck}/(6.89*100*{wx_pv}))", "-", "0.8 fck/(6.89 pt) ≥ 1", f"{AA} Eq. 5.2.2, p. 77", "pt in per cent", name="wx_be")
    L("Concrete share", "τc", "=0.85*SQRT(0.8*{fck})*(SQRT(1+5*{wx_be})-1)/(6*{wx_be})", "MPa", "0.85 √(0.8 fck)(√(1+5β) - 1)/(6β)", f"{AA} Eq. 5.2.2, p. 77", "", name="wx_tc", fmt="0.000")
    L("Concrete share counted", "", "=IF({wx_N}>0,{wx_tc},0)", "MPa", "0 when the wall line is in net tension", "Design judgement, on the safe side", "Tension opens the cracks and removes the aggregate interlock", name="wx_tu", fmt="0.000")
    L("Horizontal steel needed", "Ah/s", "=MAX(0.0025*{wx_t}*10^6,({wx_tv}-{wx_tu})*{wx_t}*10^6/(0.87*{fyv}))", "mm²/m", "(τv - τc) t/(0.87 fyv), at least 0.25 %", f"{AA} Eq. 5.2.4, p. 77; 5.1, p. 76", "", name="wx_Ah", fmt="#,##0")
    L("Horizontal steel provided", "", "=2*PI()/4*{wx_hd}^2*1000/{wx_hs}", "mm²/m", "two curtains", "", "", name="wx_Ap", fmt="#,##0")
    L("Shear", "", '=IF(AND({wx_tv}<={wx_tm},{wx_Ap}>={wx_Ah}),"OK","CHECK")', kind="check", source=f"{AA} 5.2, p. 76-77")
    b.section(ws, "Construction joint")
    L("Vertical steel ratio needed", "Ast/Ag", "=MAX(0.0025,0.92/{fy}*({wx_tv}-{wx_N}/({wx_t}*{wx_L}*1000)))", "-", "0.92/fy (τv - Pu/Ag)", f"{AA} Eq. 5.7, p. 80", "Shear friction across the joint; compression helps", name="wx_J", fmt="0.00%")
    L("Construction joint", "", '=IF({wx_pt}>={wx_J},"OK","CHECK")', kind="check", source=f"{AA} 5.7, p. 80")
    b.section(ws, "Pier with bending in both directions")
    L("Pier, storey and cut", "", "P2|1|B", "", "pier|storey|B or T", "Sheet Piers", "The proposed cut has the largest use", name="wp_mark", kind="edit")
    get = lambda key: f"=INDEX(<Piers.{key}>,MATCH({{wp_mark}},<Piers.key>,0))"                                                # noqa: E731
    for name, sym, key, label, unit, fmt in (("wp_N", "Pu", "NEYT", "Axial force, earthquake Y with least compression", "kN", "#,##0"), ("wp_A", "Mux", "AEYT", "Moment about X", "kN m", "#,##0"), ("wp_B", "Muy", "BEYT", "Moment about Y", "kN m", "#,##0"),
                                             ("wp_P", "Mux1", "PEYT", "Capacity about X at this axial force", "kN m", "#,##0"), ("wp_Q", "Muy1", "QEYT", "Capacity about Y at this axial force", "kN m", "#,##0"), ("wp_U", "", "U", "Largest use of all combinations", "-", "0.00"),
                                             ("wp_s", "σ", "sg", "Largest elastic compression, gross section", "MPa", "0.0"), ("wp_R", "", "Rb", "Strength of one boundary zone as a short column", "kN", "#,##0")):
        L(label, sym, get(key), unit, "", "Sheets Piers and Pier_PM", "", name=name, fmt=fmt)
    L("Use in this combination", "", "={wp_A}/{wp_P}+{wp_B}/{wp_Q}", "-", "Mux/Mux1 + Muy/Muy1 ≤ 1", f"{IS} 39.6 with αn = 1", "Lower limit of the exponent, on the safe side", name="wp_u", fmt="0.00")
    L("Axial force and bending", "", '=IF({wp_U}<=1,"OK","CHECK")', kind="check", source=f"{IS} 39.6; {AA} 5.4, p. 78")
    L("Boundary element needed", "", '=IF({wp_s}>0.2*{fck},"YES","NO")', "", "σ > 0.2 fck", f"{AA} 5.3 (a), p. 78", "Closed links must confine the compressed wall ends")
    L("Force in the boundary zone", "", "={wp_s}*{Lc}*{tw}/1000", "kN", "σ × 1,400 × 600 mm", f"{AA} 5.3, p. 78", "", name="wp_F", fmt="#,##0")
    L("Boundary zone", "", '=IF({wp_F}<={wp_R},"OK","CHECK")', kind="check", source=f"{AA} 5.3, p. 78")


# =========================================================================== coupling beams

LINTEL_BARS = ((4, 20), (4, 25), (4, 28), (6, 25), (4, 32), (6, 28), (8, 25), (6, 32), (8, 28), (10, 28), (8, 32), (10, 32), (12, 32), (14, 32))
LINTEL_BANDS = ((1, 5), (6, 8), (9, 12), (13, 16), (17, 20), (21, 25))


def lintel_actions(row):
    """Magnitudes of V and M (larger of both faces), N at mid-span and the rotation for the five load effects."""
    out = {}
    for load in LOADS:
        for p, unit in (("V", "kN"), ("M", "kNm")):
            out[f"{p}_{unit}_{load}"] = max(abs(row[f"{p}_left_{unit}_{load}"]), abs(row[f"{p}_right_{unit}_{load}"]))
        out[f"N_kN_{load}"], out[f"R_{load}"] = row[f"N_axial_kN_{load}"], abs(row[f"rotation_rad_{load}"])
    return out


def diagonal_force(a, angle_deg):
    """Largest force (kN) of one diagonal: V/(2 sin) + |N|/(2 cos), shear and axial force of the same combination."""
    sin, cos = math.sin(math.radians(angle_deg)), math.cos(math.radians(angle_deg))
    pairs = [(1.2 * a["V_kN_D"] + 1.5 * a["V_kN_L"], abs(1.2 * a["N_kN_D"] + 1.5 * a["N_kN_L"]))]
    pairs += [(a["V_kN_D"] + .3 * a["V_kN_L"] + a[f"V_kN_{e}"], abs(a["N_kN_D"] + .3 * a["N_kN_L"]) + a[f"N_kN_{e}"]) for e in ("EX", "EY", "ETH")]
    return max(v / (2 * sin) + n / (2 * cos) for v, n in pairs)


def lintel_bars(d, angle_deg, reserve=1.02):
    """Bars of one diagonal for every storey; the largest diagonal force of a band of storeys governs."""
    force = {}
    for r in d["Coupling_Beams"]:
        s = int(r["storey"])
        force[s] = max(force.get(s, 0), diagonal_force(lintel_actions(r), angle_deg))
    out = {}
    for low, high in LINTEL_BANDS:
        need = reserve * 1000 * max(force[s] for s in range(low, high + 1)) / (.87 * 550)
        choice = next(x for x in LINTEL_BARS if rc.bar_area_mm2(*x) >= need)
        out.update({s: choice for s in range(low, high + 1)})
    return out


def coupling_beams(b, d):
    ws = b.sheet("Coupling_Beams", "9a  Coupling beams (wall lintels): diagonal reinforcement of all 100 lintels", "The lintels above the openings are the coupling beams of the core: 2.0 m clear span, 1.5 m deep, 0.6 m thick, four in every storey.", columns=[("", 10)] * 60, tab="6A4CE2")
    from openpyxl.utils import get_column_letter
    for i, width in enumerate((34, 10, 12, 10, 30, 34, 44), 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Geometry and limits")
    L("Depth", "D", 1500, "mm", "", MODEL, "Storey height 3.8 m less the 2.3 m opening", name="lD")
    L("Span to depth", "ln/D", "={ow}/{lD}", "-", "", "", "Deep beam: a sliding shear failure is likely with ordinary bars", name="lr", fmt="0.00")
    L("Concrete edge to the centre of a diagonal at the wall face", "a", 190, "mm", "", CHOICE, "Room for cover, links, the edge bars and half of the bundle", name="cb_a", kind="edit")
    L("Angle of the diagonals", "α", "=DEGREES(ATAN(({lD}-2*{cb_a})/{ow}))", "deg", "tan α = (D - 2a)/ln", f"Geometry; {AA} Fig. 5-1, p. 80", "", name="cb_al", fmt="0.00")
    L("", "sin α", "=SIN(RADIANS({cb_al}))", "-", "", "", "", name="cb_sn", fmt="0.0000")
    L("", "cos α", "=COS(RADIANS({cb_al}))", "-", "", "", "", name="cb_cs", fmt="0.0000")
    L("Earthquake shear stress above which diagonals are required", "τve,lim", "=0.1*SQRT({fck})*{ow}/{lD}", "MPa", "0.1 √fck (Ls/D)", f"{AA} Eq. 5.5.2 (a), p. 78", "", name="cb_tr", fmt="0.000")
    L("The same as a shear force", "", "={cb_tr}*{tw}*{lD}/1000", "kN", "stress × gross section t D", "Conversion of components/sections/lintel_diagonal_design.py", "", name="cb_Vt", fmt="#,##0")
    b.section(ws, "Links around each diagonal bundle")
    L("Outer width of the links", "b1", 340, "mm", "in the wall thickness", CHOICE, "", name="cb_b1", kind="edit")
    L("Outer depth of the links", "b2", 190, "mm", "", CHOICE, "Up to three layers of four T32 bars, 32 mm clear", name="cb_b2", kind="edit")
    L("Largest distance of held bars", "h", 170, "mm", "one cross tie in the middle", CHOICE, "", name="cb_h", kind="edit")
    L("Link diameter", "φl", 12, "mm", "", CHOICE, "", name="cb_dl", kind="edit")
    L("Link spacing", "s", 70, "mm", "not above 100 mm", CHOICE, f"{AA} 5.5 (2)(b), p. 79", name="cb_s", kind="edit")
    L("Gross to core area", "Ag/Acc", "=({cb_b1}+2*{cov_w})*({cb_b2}+2*{cov_w})/({cb_b1}*{cb_b2})", "-", "core plus the wall cover on each side", f"{AA} 4.3, p. 68", "The bundle is treated as a small column", name="cb_g", fmt="0.00")
    L("Leg area needed", "Ash", "=MAX(0.18*{cb_s}*{cb_h}*{fck}/{fy}*({cb_g}-1),0.05*{cb_s}*{cb_h}*{fck}/{fy})", "mm²", "max(0.18 s h fck/fy (Ag/Acc - 1), 0.05 s h fck/fy)", f"{AA} Eq. 4.3.3, p. 68-69", "", name="cb_Ash", fmt="0.0")
    L("Links of the diagonals", "", '=IF(AND(PI()/4*{cb_dl}^2>={cb_Ash},{cb_s}<=100,{cb_h}<=300),"OK","CHECK")', kind="check", source=f"{AA} 5.5 (2)(b), p. 79; 4.3, p. 67-69")
    L("Both bundles fit in the wall thickness", "", '=IF({cb_b1}+2*({cov_w}+20)<={tw},"OK","CHECK")', kind="check", source="Geometry", why="The bundles cross at mid-span: one bundle passes between the bars of the other")
    b.section(ws, "Bars of one diagonal by storey (the same in all four lintels)")
    angle = math.degrees(math.atan((1500 - 2 * 190) / 2000))
    bars = lintel_bars(d, angle)
    c = [dict(key="storey", head="Storey", fmt="0"), dict(key="n", head="Bars in one diagonal", fmt="0", kind="edit"), dict(key="dia", head="Diameter", unit="mm", fmt="0", kind="edit"),
         dict(key="As", head="Area", unit="mm²", fmt="#,##0", formula="=[n]*PI()/4*[dia]^2"), dict(key="V", head="Largest Vu of the storey", unit="kN", fmt="#,##0", formula="=_xlfn.MAXIFS(<CouplingBeams.Vu>,<CouplingBeams.storey>,[storey])"),
         dict(key="F", head="Largest diagonal force", unit="kN", fmt="#,##0", formula="=_xlfn.MAXIFS(<CouplingBeams.F>,<CouplingBeams.storey>,[storey])"),
         dict(key="VR", head="Shear that the diagonals carry", unit="kN", fmt="#,##0", formula="=1.74*{fy}*{cb_sn}*[As]/1000"),
         dict(key="la", head="Anchorage 1.5 Ld", unit="mm", fmt="#,##0", formula="=1.5*{fyd}*[dia]/(4*{tbd})"),
         dict(key="ok", head="Bars and anchorage", kind="check", check="Diagonal bars: at least 4, anchorage within the 2.0 m flange", source=f"{AA} 5.5 (2)(b), (3), p. 79", formula='=IF(AND([n]>=4,[dia]>=8,[la]<=2000),"OK","CHECK")')]
    b.table(ws, "LintelBars", c, [dict(storey=s, n=bars[s][0], dia=bars[s][1]) for s in range(1, 26)], filters=False)
    sheet, let, f, l_ = b.tables["LintelBars"]
    b.scatter(ws, f"J{f - 1}", "Lintel shear and diagonal strength", "Shear (kN)", "Storey", [("Largest Vu", (sheet, let["V"], f, l_), (sheet, let["storey"], f, l_), "line"), ("Strength of the diagonals", (sheet, let["VR"], f, l_), (sheet, let["storey"], f, l_), "line")])
    rows = [dict(lintel_actions(r), mark=f"{r['spandrel']}-{int(r['storey']):02d}", bay=r["bay"], storey=int(r["storey"]), piers=f"{r['left_pier']}-{r['right_pier']}") for r in d["Coupling_Beams"]]
    c = [dict(key="mark", head="Lintel"), dict(key="bay", head="Opening"), dict(key="storey", head="Storey", fmt="0"), dict(key="piers", head="Between")]
    c += raw("V_kN", "V", "kN", fmt="#,##0") + raw("M_kNm", "M at the face", "kN m", fmt="#,##0") + raw("N_kN", "Axial force (tension +)", "kN", fmt="#,##0") + raw("R", "Chord rotation", "rad", fmt="0.00000")
    c += [dict(key="VE", head="Largest earthquake shear", unit="kN", fmt="#,##0", formula="=" + quake("V_kN")), dict(key="tve", head="τve", unit="MPa", fmt="0.00", formula="=[VE]*1000/({tw}*{lD})"),
          dict(key="dg", head="Diagonals required", formula='=IF([tve]>{cb_tr},"YES","NO")'),
          dict(key="Vu", head="Vu", unit="kN", fmt="#,##0", formula=f"=MAX({magnitude('V_kN')})"), dict(key="Mu", head="Mu at the face", unit="kN m", fmt="#,##0", formula=f"=MAX({magnitude('M_kNm')})"),
          dict(key="F", head="Largest force of one diagonal", unit="kN", fmt="#,##0", formula="=MAX(({gD1}*[V_kN_D]+{gL1}*[V_kN_L])/(2*{cb_sn})+ABS({gD1}*[N_kN_D]+{gL1}*[N_kN_L])/(2*{cb_cs})," + ",".join(f"([V_kN_D]+{{lam}}*[V_kN_L]+[V_kN_{e}])/(2*{{cb_sn}})+(ABS([N_kN_D]+{{lam}}*[N_kN_L])+[N_kN_{e}])/(2*{{cb_cs}})" for e in ("EX", "EY", "ETH")) + ")"),
          dict(key="Av", head="Steel of one diagonal, shear only", unit="mm²", fmt="#,##0", formula="=[Vu]*1000/(1.74*{fy}*{cb_sn})"), dict(key="Ad", head="Shear and axial force", unit="mm²", fmt="#,##0", formula="=[F]*1000/{fyd}"), dict(key="Ap", head="Provided", unit="mm²", fmt="#,##0", formula="=INDEX(<LintelBars.As>,[storey])"),
          dict(key="u", head="Use", fmt="0.00", formula="=MAX([Av],[Ad])/[Ap]"), dict(key="ok", head="Diagonals", kind="check", check="Coupling beam diagonal steel", source=f"{AA} 5.5 (2), Eq. 5.5.2 (b), p. 78-79", formula='=IF([u]<=1,"OK","CHECK")'),
          dict(key="uM", head="End moment / moment of the diagonals", fmt="0.00", formula="=[Mu]/(0.87*{fy}*[Ap]*COS(RADIANS({cb_al}))*({lD}-2*{cb_a})/10^6)"),
          dict(key="okM", head="End moment", kind="check", check="Coupling beam end moment on the diagonals", source=f"Couple of the two diagonals; {AA} 5.5 (2), p. 78-79", formula='=IF([uM]<=1,"OK","CHECK")'),
          dict(key="uA", head="Vu / ACI limit", fmt="0.00", formula="=[Vu]*1000/(0.85*0.83*SQRT(0.8*{fck})*{tw}*{lD})"),
          dict(key="rot", head="Chord rotation, design earthquake", unit="mrad", fmt="0.00", formula="=1000*MAX({Rmu}*[R_EX],{Rmu}*[R_EY],[R_ETH])")]
    b.table(ws, "CouplingBeams", c, rows)
    for text in ("V and M: larger value of the two faces. The response spectrum values are scaled to the ESM base shear and divided by Rμ Ωu; the rotations of the last column are at the level of the design earthquake (Rμ times the spectrum value, or the time history itself).",
                 "Vu/(1.74 fy sin α) is the steel of each of the two diagonals (Annex A Eq. 5.5.2 (b), p. 79). The end moment follows from the same bars because M = V ln/2 for a lintel that is bent in double curvature; both are checked.",
                 "Axial force: 5.5 (2) gives the axial compression to the diagonals as well but no formula for it. From the forces at a joint each diagonal carries V/(2 sin α) + |N|/(2 cos α), with V and N of the same earthquake; the steel alone resists it. For N = 0 this is Eq. 5.5.2 (b).",
                 "N is the mean of both faces of the lintel. The rigid floor of the model holds the top edge of the lintel also at mid-span and makes N jump there; only the mean passes from pier to pier. The time-history value acts together with the largest shear.",
                 "ACI limit: 0.85 × 0.83 √f'c Acw with f'c = 0.8 fck (ACI 318-19 18.10.7.4 (a)). NBC 105:2025 has no such limit; the column is a comparison, the ACI page was not checked for this workbook.",
                 "Rotation: elastic, with the lintels at half of their gross stiffness like the walls. Naish et al. (2013), Table 5 (register L112), gives plastic rotations of 0.006-0.007 rad for immediate occupancy, 0.018-0.020 for life safety and 0.035-0.045 for collapse prevention for diagonally reinforced beams with ln/h below 2. "
                 "The PEER TBI guidelines (register L046, Table 4-3, p. 4-24) would use a lower stiffness, 0.07 ln/h of the flexural stiffness, which reduces the shear and raises the rotation. A nonlinear history has to confirm the rotation."):
        b.note(ws, text, width=24)


def coupling_example(b, d):
    ws = b.sheet("Coupling_Example", "9b  Coupling beam, worked example step by step", "Choose a lintel in the yellow cell.", tab="6A4CE2")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Lintel and its actions")
    L("Lintel", "", "S1-02", "", "spandrel-storey", "Sheet Coupling_Beams", "Storey 2 has the largest shear", name="lx_mark", kind="edit")
    for name, sym, key, label, unit, fmt in (("lx_VD", "VD", "V_kN_D", "Shear, dead load", "kN", "#,##0"), ("lx_VL", "VL", "V_kN_L", "Shear, live load", "kN", "#,##0"), ("lx_VE", "VE", "VE", "Largest earthquake shear", "kN", "#,##0"),
                                             ("lx_M", "Mu", "Mu", "End moment", "kN m", "#,##0"), ("lx_ND", "ND", "N_kN_D", "Axial force, dead load (tension +)", "kN", "#,##0"), ("lx_NL", "NL", "N_kN_L", "Axial force, live load", "kN", "#,##0"), ("lx_VX", "", "V_kN_EX", "Shear, response spectrum X", "kN", "#,##0"), ("lx_NX", "NE", "N_kN_EX", "Axial force, response spectrum X", "kN", "#,##0"), ("lx_F", "F", "F", "Largest force of one diagonal, all combinations", "kN", "#,##0"), ("lx_s", "", "storey", "Storey", "", "0"), ("lx_r", "θ", "rot", "Chord rotation, design earthquake", "mrad", "0.00")):
        L(label, sym, lookup("CouplingBeams", key, "lx_mark"), unit, "", "Sheet Coupling_Beams", "", name=name, fmt=fmt)
    b.section(ws, "Are diagonals required?")
    L("Earthquake shear stress", "τve", "={lx_VE}*1000/({tw}*{lD})", "MPa", "VE/(t D)", f"{AA} 5.5, p. 78", "", name="lx_t")
    L("Limit", "", "={cb_tr}", "MPa", "0.1 √fck (Ls/D)", f"{AA} Eq. 5.5.2 (a), p. 78", "", fmt="0.00")
    L("Result", "", '=IF({lx_t}>{cb_tr},"Diagonals must carry the whole earthquake action","Ordinary bars are allowed")', "", "", f"{AA} 5.5 (2), p. 78-79", "A short deep beam slides along a vertical crack when only ordinary bars are used")
    b.section(ws, "Diagonal steel")
    L("Design shear", "Vu", "=MAX({gD1}*{lx_VD}+{gL1}*{lx_VL},{lx_VD}+{lam}*{lx_VL}+{lx_VE})", "kN", "larger of 1.2 D + 1.5 L and D + λ L + E", f"{N} 3.6.1, p. 19", "", name="lx_V", fmt="#,##0")
    L("Angle", "α", "={cb_al}", "deg", "tan α = (D - 2a)/ln", "Sheet Coupling_Beams", "", fmt="0.00")
    L("Steel of each diagonal", "Asd", "={lx_V}*1000/(1.74*{fy}*{cb_sn})", "mm²", "Vu/(1.74 fy sin α)", f"{AA} Eq. 5.5.2 (b), p. 79", "1.74 = 2 × 0.87: one diagonal in tension and one in compression", name="lx_A", fmt="#,##0")
    L("Force of one diagonal with the axial force, earthquake X", "F", "=({lx_VD}+{lam}*{lx_VL}+{lx_VX})/(2*{cb_sn})+(ABS({lx_ND}+{lam}*{lx_NL})+{lx_NX})/(2*{cb_cs})", "kN", "V/(2 sin α) + |N|/(2 cos α)", f"{AA} 5.5 (2), p. 78-79; forces at the joint", "The clause gives shear, moment and axial compression to the diagonals", name="lx_FX", fmt="#,##0")
    L("Steel of each diagonal with the axial force", "Asd", "={lx_F}*1000/{fyd}", "mm²", "F/(0.87 fy), all combinations", "", "", name="lx_A2", fmt="#,##0")
    L("Bars", "n", "=INDEX(<LintelBars.n>,{lx_s})", "-", "", "Sheet Coupling_Beams", "", name="lx_n", fmt="0")
    L("Diameter", "φ", "=INDEX(<LintelBars.dia>,{lx_s})", "mm", "", "Sheet Coupling_Beams", "", name="lx_d", fmt="0")
    L("Steel provided", "", "={lx_n}*PI()/4*{lx_d}^2", "mm²", "", "", "", name="lx_Ap", fmt="#,##0")
    L("Shear strength", "VR", "=1.74*{fy}*{cb_sn}*{lx_Ap}/1000", "kN", "1.74 fy sin α Asd", f"{AA} Eq. 5.5.2 (b), p. 79", "", name="lx_R", fmt="#,##0")
    L("Diagonal steel", "", '=IF({lx_Ap}>=MAX({lx_A},{lx_A2}),"OK","CHECK")', kind="check", source=f"{AA} 5.5, p. 79")
    L("Moment that the same bars carry", "MR", "=0.87*{fy}*{lx_Ap}*COS(RADIANS({cb_al}))*({lD}-2*{cb_a})/10^6", "kN m", "0.87 fy Asd cos α (D - 2a)", "Couple at the wall face", "Equal to VR ln/2 by geometry", name="lx_MR", fmt="#,##0")
    L("End moment", "", '=IF({lx_MR}>={lx_M},"OK","CHECK")', kind="check", source=f"{AA} 5.5 (2), p. 78-79")
    b.section(ws, "Anchorage and links")
    L("Development length", "Ld", "={fyd}*{lx_d}/(4*{tbd})", "mm", "0.87 fy φ/(4 τbd)", f"{IS} 26.2.1", "", name="lx_Ld", fmt="#,##0")
    L("Anchorage in the wall", "", "=1.5*{lx_Ld}", "mm", "1.5 Ld", f"{AA} 5.5 (3), p. 79", "The diagonal yields in both senses", name="lx_la", fmt="#,##0")
    L("Room in the flange", "", 2000, "mm", "", MODEL, "Flange length beside the opening", name="lx_room", fmt="#,##0")
    L("Anchorage", "", '=IF({lx_la}<={lx_room},"OK","CHECK")', kind="check", source=f"{AA} 5.5 (3), p. 79")
    L("Links around the bundle", "", '="T"&{cb_dl}&" at "&{cb_s}&" mm"', "", "", f"{AA} 5.5 (2)(b), p. 79", "Sheet Coupling_Beams checks them against 4.3")
    L("Bars along the faces", "", "=2*PI()/4*{wv}^2/({ws_}*{tw})", "-", "wall bars T20 at 200 mm continue through the lintel", "Good practice for the cover concrete; not counted in the strength", "", fmt="0.00%")
    b.section(ws, "What the lintels can push into the piers")
    L("Probable shear strength", "Vo", "=1.25*2*{fy}*{cb_sn}*{lx_Ap}/1000", "kN", "1.25 fy instead of 0.87 fy", "Overstrength factor 1.25 fy of " + AA + " 4.4.1.1, p. 71, applied here by judgement", "", name="lx_Vo", fmt="#,##0")
    L("Strength over demand in this lintel", "", "={lx_Vo}/{lx_V}", "-", "Vo/Vu", "", "", name="lx_o", fmt="0.00")
    L("Sum over 25 storeys: probable strength over demand", "", "=1.25/0.87*SUM(<LintelBars.VR>)/SUM(<LintelBars.V>)", "-", "ΣVo/ΣVu", "", "", name="lx_so", fmt="0.00")
    b.note(ws, "If all lintels reach their probable strength together, the earthquake axial force that they add to a pier is larger than the design value by about this ratio. NBC 105:2025 Annex A does not ask for this capacity design of the piers. It is an open engineering judgement for the final design and is listed in sheet Issues.")


def spandrel_option(b, d):
    ws = b.sheet("Spandrel_Option", "9c  Alternative: confined piers with ordinary spandrels", "The same lintels as spandrels with straight bars and closed links instead of diagonals. One line per storey, for the lintel with the largest action.", columns=[("", 11)] * 30, tab="6A4CE2")
    b.note(ws, "Purpose: to show where Annex A allows the alternative and what it would cost in steel. The piers beside the openings are the same confined piers of sheets Pier_PM and Piers in both options.", width=16)
    get = lambda key, fn="MAXIFS": f"=_xlfn.{fn}(<CouplingBeams.{key}>,<CouplingBeams.storey>,[storey])"                        # noqa: E731
    c = [dict(key="storey", head="Storey", fmt="0"), dict(key="VE", head="Earthquake shear", unit="kN", fmt="#,##0", formula=get("VE")), dict(key="dg", head="Diagonals required", formula='=IF([VE]>{cb_Vt},"YES","NO")'),
         dict(key="Vu", head="Vu", unit="kN", fmt="#,##0", formula=get("Vu")), dict(key="Mu", head="Mu", unit="kN m", fmt="#,##0", formula=get("Mu")),
         dict(key="d", head="Effective depth", unit="mm", fmt="#,##0", formula="={lD}-60"),
         dict(key="As", head="Straight bars, top = bottom, needed", unit="mm²", fmt="#,##0", formula="=MAX(0.24*SQRT({fck})/{fy}*{tw}*[d],[Mu]*10^6/({fyd}*([d]-60)))"),
         dict(key="n", head="Bars T32, top = bottom", fmt="0", formula="=MAX(4,ROUNDUP([As]/(PI()/4*32^2),0))"),
         dict(key="MR", head="Moment strength", unit="kN m", fmt="#,##0", formula="={fyd}*[n]*PI()/4*32^2*([d]-60)/10^6"),
         dict(key="Vh", head="Shear when both ends yield", unit="kN", fmt="#,##0", formula="=1.4*2*[MR]/({ow}/1000)"), dict(key="Vd", head="Design shear", unit="kN", fmt="#,##0", formula="=MAX([Vu],[Vh])"),
         dict(key="tv", head="τv", unit="MPa", fmt="0.00", formula="=[Vd]*1000/({tw}*[d])"), dict(key="lim", head="Limit τc,max", unit="MPa", fmt="0.00", formula="=IF({fck}>=40,4,0.62*SQRT({fck}))"),
         dict(key="Av", head="Links needed", unit="mm²/m", fmt="#,##0", formula="=[Vd]*10^6/(0.87*{fyv}*[d])"),
         dict(key="ok", head="Alternative allowed", formula='=IF([dg]="YES","NO: diagonals required",IF([tv]>[lim],"NO: stress above limit","YES"))', width=24),
         dict(key="m1", head="Steel, straight bars and links", unit="kg", fmt="#,##0", formula="=7850*(2*[n]*PI()/4*0.032^2*({ow}/1000+2*{fyd}*32/(4*{tbd})/1000)+[Av]/10^6*({lD}+{tw}/2)/1000*{ow}/1000)"),
         dict(key="m2", head="Steel, two diagonals and links", unit="kg", fmt="#,##0", formula="=7850*(2*INDEX(<LintelBars.As>,[storey])/10^6*({ow}/COS(RADIANS({cb_al}))+2*INDEX(<LintelBars.la>,[storey]))/1000+2*PI()/4*({cb_dl}/1000)^2*(2*{cb_b1}+3*{cb_b2})/1000*{ow}/COS(RADIANS({cb_al}))/{cb_s})")]
    b.table(ws, "Spandrels", c, [dict(storey=s) for s in range(1, 26)], filters=False)
    for text in ("Straight bars: Mu/(0.87 fy (d - d')), top equal to bottom because the moment reverses; least steel 0.24 √fck/fy (Annex A Eq. 4.1.2, p. 60). Shear with both ends yielding: 1.4 (M + M)/ln (Eq. 4.1.3.1-4, p. 62-63). Links without a concrete share (IS 456 40.4 (a)); limit 4.0 MPa (IS 456 Table 20).",
                 "Result: ordinary spandrels are allowed only in the storeys marked YES. Everywhere else Annex A 5.5 (2), p. 78-79, asks for diagonals, and the shear at yielding comes close to or passes the stress limit of ordinary links. The design therefore keeps the diagonals in every storey, also where they are not required, so that all lintels have one detail.",
                 "ETABS names: the piers P1 to P3 and spandrels S1 to S4 of this workbook are the pier and spandrel sets of the model, so both options start from the same forces."):
        b.note(ws, text, width=16)


# =========================================================================== steel braces

TRUSSES = {"CONVENTIONAL OUTRIGGER": "Outrigger", "BELT TRUSS": "Belt truss", "CAP TRUSS": "Cap truss"}


def bay_name(text):
    """Bay "(x1,y1)-(x2,y2)" with the smaller grid point first; the crossing diagonals of a bay start at different ends."""
    ends = sorted(tuple(float(v) for v in end.strip("()").split(",")) for end in text.split(")-("))
    return "-".join(f"({x:g},{y:g})" for x, y in ends)


def braced_bays(d):
    """{(axis, line, start): storeys} of the bays that hold braces."""
    found = {}
    for r in d["Braces"]:
        (x1, y1), (x2, y2) = (tuple(float(v) for v in end.strip("()").split(",")) for end in r["bay"].split(")-("))
        key = ("X", y1, min(x1, x2)) if y1 == y2 else ("Y", x1, min(y1, y2))
        found.setdefault(key, set()).add(int(r["storey"]))
    return found


def braces(b, d):
    ws = b.sheet("Braces", "10a  Steel braces of the outrigger, belt and cap trusses", "All 112 diagonals: 350 × 350 × 16 square hollow sections, pairs that cross in 6.0 m × 3.8 m bays, hinged at both ends.", columns=[("", 10)] * 40, tab="EC4647")
    from openpyxl.utils import get_column_letter
    for i, width in enumerate((44, 12, 14, 10, 34, 38, 48), 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Section and material")
    L("Outside dimension", "D", 350, "mm", "", MODEL, "", name="br_D", kind="edit")
    L("Wall thickness", "t", 16, "mm", "", MODEL, "", name="br_t", kind="edit")
    L("Area with rounded corners", "A", 20918, "mm²", "", "excel/verification/damper_design/Taylor_FVD_Design.xlsx, sheet Sizing", "The model uses 21,376 mm² (sharp corners); the smaller area is used for the strength", name="br_A", kind="edit", fmt="#,##0")
    L("Radius of gyration", "r", "=SQRT(({br_D}^4-({br_D}-2*{br_t})^4)/12/({br_D}^2-({br_D}-2*{br_t})^2))", "mm", "√(I/A) of the square tube", "", "", name="br_r", fmt="0.0")
    L("Length between joints", "L", 7102, "mm", "√(6.0² + 3.8²) m", MODEL, "", name="br_L", fmt="#,##0")
    L("Effective length factor", "K", 1.0, "-", "", CHOICE, "Hinged ends; the support by the crossing diagonal is not counted", name="br_K", kind="edit")
    L("Young's modulus", "E", 200000, "MPa", "", f"{S8} 2.2.4.1 (page not checked)", "The model has 210,000 MPa", name="br_E", fmt="#,##0")
    L("Yield stress allowed for the braces", "", '=IF({fyb}<=350,"OK","CHECK")', kind="check", source=f"{AB} 2.1 (b), p. 86 (fy at most 350 MPa)")
    L("Slenderness of the walls", "b/t", "=({br_D}-3*{br_t})/{br_t}", "-", "(D - 3t)/t", "", "", name="br_bt", fmt="0.0")
    L("Limit for a plastic section", "", "=29.3*SQRT(250/{fyb})", "-", "29.3 ε, ε = √(250/fy)", f"{S8} Table 2 (page not checked)", "", name="br_lim", fmt="0.0")
    L("Plastic or compact section", "", '=IF({br_bt}<={br_lim},"OK","CHECK")', kind="check", source=f"{AB} 2.3, p. 86")
    b.section(ws, "Slenderness of the member")
    L("Slenderness ratio", "KL/r", "={br_K}*{br_L}/{br_r}", "-", "", "", "", name="br_s", fmt="0.0")
    L("Upper limit", "", "=6*SQRT({br_E}/{fyb})", "-", "6 √(E/fy)", f"{AB} Eq. 6.1.1, 6.1.2, p. 93", "", name="br_up", fmt="0.0")
    L("Upper limit kept", "", '=IF({br_s}<={br_up},"OK","CHECK")', kind="check", source=f"{AB} 6.1.1, p. 93")
    L("Lower limit for X-type bracing", "", "=4*SQRT({br_E}/{fyb})", "-", "4 √(E/fy)", f"{AB} Eq. 6.1.1, p. 93", "Applies to X bracing that dissipates energy in its tension diagonals", name="br_lo", fmt="0.0")
    L("Lower limit for X-type bracing kept", "", '=IF({br_s}>{br_lo},"OK","REVIEW")', kind="check", source=f"{AB} Eq. 6.1.1, p. 93", why="Not kept. The diagonals are stiff truss members, not a yielding X-braced frame. Ways out: keep them elastic at the amplified force (table), replace them by dampers (sheets FVD) or by buckling-restrained braces (sheet BRB)")
    b.section(ws, "Strength of one diagonal")
    L("Partial safety factor", "γm0", 1.10, "-", "", f"{S8} Table 5 (page not checked)", "", name="gm0")
    L("Elastic buckling stress", "fcc", "=PI()^2*{br_E}/{br_s}^2", "MPa", "π² E/(KL/r)²", f"{S8} 7.1.2.1", "", name="br_fcc", fmt="0")
    L("Slenderness parameter", "λ", "=SQRT({fyb}/{br_fcc})", "-", "√(fy/fcc)", f"{S8} 7.1.2.1", "", name="br_lam", fmt="0.000")
    L("Imperfection factor", "α", 0.21, "-", "buckling class a, hot rolled hollow section", f"{S8} Tables 7 and 10 (page not checked)", "0.34 for cold formed tubes", name="br_al", kind="edit")
    L("", "φ", "=0.5*(1+{br_al}*({br_lam}-0.2)+{br_lam}^2)", "-", "0.5 [1 + α(λ - 0.2) + λ²]", f"{S8} 7.1.2.1", "", name="br_ph", fmt="0.000")
    L("Reduction for buckling", "χ", "=MIN(1,1/({br_ph}+SQRT({br_ph}^2-{br_lam}^2)))", "-", "1/(φ + √(φ² - λ²))", f"{S8} 7.1.2.1", "", name="br_ch", fmt="0.000")
    L("Design compression strength", "Pd", "={br_ch}*{fyb}/{gm0}*{br_A}/1000", "kN", "χ fy/γm0 A", f"{S8} 7.1.2", "", name="br_Pd", fmt="#,##0")
    L("Design tension strength", "Td", "={fyb}/{gm0}*{br_A}/1000", "kN", "A fy/γm0", f"{S8} 6.2", "Yielding of the gross section", name="br_Td", fmt="#,##0")
    b.section(ws, "Amplified earthquake force")
    L("Material overstrength", "γov", 1.25, "-", "", f"{AB} 2.2, p. 86", "Used when no measured yield stress is available", name="gov")
    L("Design overstrength", "Ω", 2.0, "-", "", f"{AB} 6.2, p. 94", "", name="omB")
    L("Amplification", "", "=1.1*{gov}*{omB}", "-", "1.1 γov Ω", f"{AB} Eq. 6.2.1, 6.2.2, p. 94", "For the beams and columns beside the braces (sheet Truss_Neighbours)", name="amp")
    b.section(ws, "End connection of a diagonal")
    L("Plastic strength of the diagonal", "Ry", "={fyb}*{br_A}/1000", "kN", "A fy", f"{AB} 3.1, p. 87", "", name="br_Ry", fmt="#,##0")
    L("Least strength of the connection", "Rd", "=1.1*{gov}*{br_Ry}", "kN", "1.1 γov Ry", f"{AB} Eq. 3.1, p. 87", "The member yields before the connection breaks", name="br_Rd", fmt="#,##0")
    L("Tensile strength of the steel", "fu", 490, "MPa", "", "IS 2062, grade E350 (page not checked)", "", name="fub", kind="edit")
    L("Tensile to yield strength", "", '=IF({fub}/{fyb}>=1.15,"OK","CHECK")', kind="check", source=f"{AB} 2.1 (b)(4), p. 86")
    L("Fillet weld size", "s", 16, "mm", "", CHOICE, "Four welds: slotted tube on a gusset plate", name="wld", kind="edit")
    L("Partial factor of a shop weld", "γmw", 1.25, "-", "", f"{S8} Table 5", "", name="gmw")
    L("Weld length on each side", "Lw", "=ROUNDUP({br_Rd}*1000/(4*0.7*{wld}*{fub}/(SQRT(3)*{gmw}))/10,0)*10", "mm", "Rd/(4 × 0.7 s fu/(√3 γmw))", f"{S8} 10.5.7.1.1", "A full penetration butt weld satisfies the rule without this check (Annex B 3.1 (b), p. 87)", name="wL", fmt="#,##0")
    L("Gusset thickness", "tg", 32, "mm", "", CHOICE, "", name="tg", kind="edit")
    L("Width that carries the force", "bg", "=2*{wL}*TAN(RADIANS(30))+{br_D}", "mm", "30° spread along the weld (Whitmore)", "Usual practice, not a clause of NBC 105", "", name="bg", fmt="#,##0")
    L("Yield strength of the gusset", "", "={bg}*{tg}*{fyb}/{gm0}/1000", "kN", "bg tg fy/γm0", f"{S8} 6.2", "", name="gR", fmt="#,##0")
    L("Gusset", "", '=IF({gR}>={br_Rd},"OK","CHECK")', kind="check", source=f"{AB} Eq. 3.1, p. 87")
    L("Net section at the slot", "An", "={br_A}-2*({tg}+2)*{br_t}", "mm²", "A - 2 (tg + 2) t", f"{S8} 6.3", "", name="br_An", fmt="#,##0")
    L("Plates needed beside the slot", "", "=MAX(0,{br_Rd}*1000*1.25/(0.9*{fub})-{br_An})", "mm²", "Rd γm1/(0.9 fu) - An", f"{S8} 6.3.1", "Two plates share this area; without them the slot breaks before the tube yields", name="br_pl", fmt="#,##0")
    b.section(ws, "All diagonals")
    rows = [dict(r, bay=bay_name(r["bay"]), name=TRUSSES[r["family"]], storey=int(r["storey"]), object=int(r["object"])) for r in d["Braces"]]
    c = [dict(key="bay", head="Bay (x, y of the two grid points, m)", fmt="@"), dict(key="object", head="Object", fmt="0"), dict(key="name", head="Truss"), dict(key="storey", head="Storey", fmt="0"), dict(key="plane", head="Plane")]
    c += raw("N_kN", "N", "kN", fmt="#,##0")
    c += [dict(key="Nc", head="Largest compression", unit="kN", fmt="#,##0", formula=f"=MAX(0,{largest('N_kN', -1)})"), dict(key="Nt", head="Largest tension", unit="kN", fmt="#,##0", formula=f"=MAX(0,{largest('N_kN')})"),
          dict(key="uc", head="Use, compression", fmt="0.00", formula="=[Nc]/{br_Pd}"), dict(key="ut", head="Use, tension", fmt="0.00", formula="=[Nt]/{br_Td}"),
          dict(key="ok", head="Strength", kind="check", check="Brace compression and tension", source=f"{S8} 6.2, 7.1.2", formula='=IF(MAX([uc],[ut])<=1,"OK","CHECK")'),
          dict(key="Na", head="Amplified force", unit="kN", fmt="#,##0", formula="=ABS([N_kN_D]+{lam}*[N_kN_L])+{amp}*" + quake("N_kN")), dict(key="ua", head="Amplified force / Pd", fmt="0.00", formula="=[Na]/{br_Pd}"),
          dict(key="el", head="Elastic at the amplified force", formula='=IF([ua]<=1,"YES","NO")'),
          dict(key="et", head="Elastic length change, time history", unit="mm", fmt="0.00", formula="=1000*[e]"), dict(key="vt", head="Velocity, time history", unit="mm/s", fmt="0.0", formula="=1000*[v]"),
          dict(key="e", head="Length change", unit="m", fmt="0.00000"), dict(key="v", head="Velocity", unit="m/s", fmt="0.0000")]
    b.table(ws, "Braces", c, [dict(r, e=r["elongation_m_ETH"], v=r["velocity_m_per_s_ETH"]) for r in rows])
    for text in ("K-type bracing is not permitted (Annex B 6.1, p. 93); the diagonals of this project cross in X shape. Annex B 6.1.2, p. 93, asks for a similar response in both directions of loading; every bay has both diagonals.",
                 "Length change and velocity belong to the design earthquake (time-history mean, not divided by Rμ). They show how little stroke a damper finds at these places while the braces are elastic; the sheets FVD use the building without the braces at the damper positions."):
        b.note(ws, text, width=12)


def truss_neighbours(b, d):
    ws = b.sheet("Truss_Neighbours", "10b  Columns and beams beside the braces", "Annex B 6.2 (p. 94) asks that beams and columns beside the braces carry gravity plus 1.1 γov Ω = 2.75 times the earthquake action.", columns=[("", 9)] * 40, tab="EC4647")
    keys = [r for r in d["Columns"] if int(r["storey"]) in (23, 25)]
    pick = lambda name: "IF([size]=1100,{" + name + "A},{" + name + "B})"                                                  # noqa: E731
    col = lambda k: f"INDEX(<Columns.{k}>,[row])"                                                                             # noqa: E731
    cap = lambda n: f"IF([size]=1100,{interpolate(n, 'CurveA')},{interpolate(n, 'CurveB')})"                              # noqa: E731
    c = [dict(key="key", head="Column", width=11), dict(key="storey", head="Storey", fmt="0"), dict(key="size", head="Side", unit="mm", fmt="0"), dict(key="row", head="Row in Columns", fmt="0", formula="=MATCH([key],<Columns.key>,0)")]
    for e in ("EX", "EY", "ETH"):
        c += [dict(key=f"X{e}", head=f"M, sway X, {e}", unit="kN m", fmt="#,##0", formula=f"=ABS({col('MX_D')}+{{lam}}*{col('MX_L')})+{{amp}}*{col('MX_' + e)}"), dict(key=f"Y{e}", head="M, sway Y", unit="kN m", fmt="#,##0", formula=f"=ABS({col('MY_D')}+{{lam}}*{col('MY_L')})+{{amp}}*{col('MY_' + e)}")]
        for s, n in (("C", f"=-({col('N_D')}+{{lam}}*{col('N_L')})+{{amp}}*{col('N_' + e)}"), ("T", f"=-({col('N_D')}+{{lam}}*{col('N_L')})-{{amp}}*{col('N_' + e)}")):
            k = e + s
            a = f"MAX(1,MIN(2,2/3+5/3*[N{k}]/{pick('Puz')}))"
            c += [dict(key=f"N{k}", head=f"N {'largest' if s == 'C' else 'least'}", unit="kN", fmt="#,##0", formula=n), dict(key=f"R{k}", head="M capacity", unit="kN m", fmt="#,##0", formula="=" + cap(f"[N{k}]")),
                  dict(key=f"U{k}", head=f"Use {e}{'+' if s == 'C' else '-'}", fmt="0.00", formula=f"=([X{e}]/[R{k}])^{a}+([Y{e}]/[R{k}])^{a}")]
    states = [e + s for e in ("EX", "EY", "ETH") for s in "CT"]
    c += [dict(key="U", head="Largest use", fmt="0.00", formula="=MAX(" + ",".join(f"[U{k}]" for k in states) + ")"),
          dict(key="ok", head="Columns beside braces", kind="check", check="Columns beside the braces at the amplified action", source=f"{AB} Eq. 6.2.1, 6.2.2, p. 94", formula='=IF([U]<=1,"OK","REVIEW")')]
    b.table(ws, "TrussColumns", c, [dict(key=f"{r['x_m']:g}|{r['y_m']:g}|{int(r['storey'])}", storey=int(r["storey"]), size=int(r["size_mm"])) for r in keys], filters=False)
    rows = []
    for (axis, line, start), storeys in sorted(braced_bays(d).items()):
        for s in sorted(storeys):
            rows += [dict(key=span_key(axis, line, start, floor), floor=floor, chord=f"{'lower' if floor < s else 'upper'} chord, storey {s}") for floor in (s - 1, s)]
    have = {span_key(r["direction"], r["line_m"], r["from_m"], r["storey"]) for r in d["Beam_Spans"]}
    rows = [r for r in rows if r["key"] in have]
    val = lambda k: f"INDEX(<Beams.{k}>,[row])"                                                                                # noqa: E731
    dgn = lambda k: f'INDEX(<BeamDesign.{k}>,MATCH({val("group")}&"-"&TEXT([floor],"00"),<BeamDesign.mark>,0))'               # noqa: E731
    big = lambda p, s: f"{s}({val(p + '_D')}+{{lam}}*{val(p + '_L')})+{{amp}}*MAX({val(p + '_EX')},{val(p + '_EY')},{val(p + '_ETH')})"   # noqa: E731
    c = [dict(key="key", head="Beam span", width=11), dict(key="floor", head="Floor", fmt="0"), dict(key="chord", head="Place", width=22), dict(key="row", head="Row in Beams", fmt="0", formula="=MATCH([key],<Beams.key>,0)"),
         dict(key="H", head="Top moment, amplified", unit="kN m", fmt="#,##0", formula=f"=MAX(0,{big('Mi', '-')},{big('Mj', '-')})"), dict(key="S", head="Bottom moment, amplified", unit="kN m", fmt="#,##0", formula=f"=MAX(0,{big('Mi', '')},{big('Mj', '')},{big('Mspan', '')})"),
         dict(key="Rt", head="Strength, top", unit="kN m", fmt="#,##0", formula="=" + dgn("Mrt")), dict(key="Rb", head="Strength, bottom", unit="kN m", fmt="#,##0", formula="=" + dgn("Mrb")),
         dict(key="U", head="Use", fmt="0.00", formula="=MAX([H]/[Rt],[S]/[Rb])"),
         dict(key="ok", head="Beams beside braces", kind="check", check="Beams beside the braces at the amplified action", source=f"{AB} Eq. 6.2.2, p. 94", formula='=IF([U]<=1,"OK","REVIEW")')]
    b.table(ws, "TrussBeams", c, rows, filters=False)
    for text in ("REVIEW means: the member that was designed for the ordinary combinations does not carry the amplified action. The rule belongs to frames whose braces yield. If the final design keeps the steel diagonals, these members need more steel in storeys 22 to 25, or the diagonals become dampers or buckling-restrained braces whose force is limited by their own strength.",
                 "The axial force of the chord beams is not in the model because every floor is rigid in its plane. Sheet Diaphragm gives the tie steel that takes the horizontal part of the brace forces."):
        b.note(ws, text, width=24)


# =========================================================================== slab, floor, load path, foundation

SLAB_CASES = (("Corner panels", "(0,0), (0,12), (18,0), (18,12)", "4: two adjacent edges discontinuous", 0.047, 0.035),
              ("Side panels at the core", "(0,6), (18,6), (6,0), (12,0), (6,12), (12,12)", "2, 3: one edge discontinuous", 0.037, 0.028),
              ("Wing panels", "(-6,6), (24,6)", "7: three edges discontinuous", 0.057, 0.043))


def slabs(b, d):
    ws = b.sheet("Slab", "12  Floor slab", "Two-way slab of 150 mm on beams and core walls: strength with the code coefficients, deflection by calculation, free edges at the lift shafts.", tab="00B894")
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    panels = d["Slab_Panels"]
    normal, shaft = ([r for r in panels if ("shaft" in r["panel"]) is s] for s in (False, True))
    b.section(ws, "Load, span and bars")
    L("Design load", "wu", "={gD1}*({gc}*{hs}/1000+{wf}+{wp})+{gL1}*{wl}", "kN/m²", "1.2 D + 1.5 L", f"{N} Eq. 3.6 (1), p. 19", "", name="sl_w", fmt="0.00")
    L("Service load", "w", "={gc}*{hs}/1000+{wf}+{wp}+{wl}", "kN/m²", "D + L", "", "Deflection", name="sl_ws", fmt="0.00")
    L("Effective span", "l", "=6000-{bw}", "mm", "clear span, supports 600 mm wide", f"{IS} 22.2 (b)", "Both directions, ly/lx = 1.0", name="sl_l", fmt="#,##0")
    L("Clear cover", "c", 20, "mm", "", f"{IS} 26.4.2, mild exposure. " + CHOICE, "", name="sl_c", kind="edit")
    L("Bar diameter", "φ", 10, "mm", "", CHOICE, "", name="sl_b", kind="edit")
    L("Spacing, bottom bars", "s", 150, "mm", "", CHOICE, "Both directions", name="sl_sb", kind="edit")
    L("Spacing, top bars over beams and walls", "s'", 150, "mm", "", CHOICE, "Both directions", name="sl_st", kind="edit")
    L("Effective depth, inner layer", "d", "={hs}-{sl_c}-1.5*{sl_b}", "mm", "D - c - 1.5 φ", "", "Smaller depth used for both directions", name="sl_d", fmt="0")
    L("Bottom steel", "As", "=PI()/4*{sl_b}^2*1000/{sl_sb}", "mm²/m", "", "", "", name="sl_Ab", fmt="0")
    L("Top steel", "As'", "=PI()/4*{sl_b}^2*1000/{sl_st}", "mm²/m", "", "", "", name="sl_At", fmt="0")
    L("Least steel", "", "=0.0012*1000*{hs}", "mm²/m", "0.12 % of the section", f"{IS} 26.5.2.1", "", name="sl_Am", fmt="0")
    L("Steel at least the minimum", "", '=IF(MIN({sl_Ab},{sl_At})>={sl_Am},"OK","CHECK")', kind="check", source=f"{IS} 26.5.2.1")
    L("Bar spacing", "", '=IF(MAX({sl_sb},{sl_st})<=MIN(3*{sl_d},300),"OK","CHECK")', kind="check", source=f"{IS} 26.3.3 (b)")
    for name, a, text in (("sl_Rb", "sl_Ab", "bottom"), ("sl_Rt", "sl_At", "top")):
        L(f"Moment capacity, {text}", "MR", f"={{fyd}}*{{{a}}}*{{sl_d}}*(1-{{{a}}}*{{fy}}/(1000*{{sl_d}}*{{fck}}))/10^6", "kN m/m", "0.87 fy As d [1 - As fy/(b d fck)]", f"{IS} G-1.1 (b)", "", name=name, fmt="0.0")
    b.section(ws, "Moments of the 6 m × 6 m panels")
    for i, (kind, where, case, neg, pos) in enumerate(SLAB_CASES):
        L(f"{kind}: support coefficient", "α-", neg, "-", f"case {case}", f"{IS} Table 26, ly/lx = 1.0 (page not checked)", where, name=f"sl_n{i}", fmt="0.000")
        L(f"{kind}: span coefficient", "α+", pos, "-", "", f"{IS} Table 26", "", name=f"sl_p{i}", fmt="0.000")
        L("Moment over the support", "M-", f"={{sl_n{i}}}*{{sl_w}}*({{sl_l}}/1000)^2", "kN m/m", "α- wu l²", f"{IS} D-1.1", "", name=f"sl_Mn{i}", fmt="0.0")
        L("Moment in the span", "M+", f"={{sl_p{i}}}*{{sl_w}}*({{sl_l}}/1000)^2", "kN m/m", "α+ wu l²", f"{IS} D-1.1", "", name=f"sl_Mp{i}", fmt="0.0")
        L("Strength", "", f'=IF(AND({{sl_Mn{i}}}<={{sl_Rt}},{{sl_Mp{i}}}<={{sl_Rb}}),"OK","CHECK")', kind="check", source=f"{IS} 38.1")
    L("Largest moment of the shell model", "", max(max(r["Mxx_kNm_m_hogging"], r["Mxx_kNm_m_sagging"], r["Myy_kNm_m_hogging"], r["Myy_kNm_m_sagging"]) for r in normal), "kN m/m",
      "element centres, 1.0 D + 1.0 L, all storeys", "tools/extract_design_demands.py, Slab_Panels.csv", "Smaller than the code moment because the element centre lies 0.75 m from the support line", name="sl_fe", fmt="0.0")
    L("Shell moment at the design load", "", "={sl_fe}*{sl_w}/{sl_ws}", "kN m/m", "", "", "Must stay below the design moment", name="sl_fu", fmt="0.0")
    L("Code moments cover the shell model", "", '=IF({sl_fu}<=MAX({sl_Mn0},{sl_Mn1},{sl_Mn2}),"OK","REVIEW")', kind="check", source="Comparison of two methods")
    b.section(ws, "Shear")
    L("Shear at the support", "Vu", "=0.5*{sl_w}*{sl_l}/1000", "kN/m", "wu l/2 (upper bound, two-way action neglected)", "", "", name="sl_V", fmt="0.0")
    L("Shear stress", "τv", "={sl_V}/{sl_d}", "MPa", "Vu/(b d)", f"{IS} 40.1", "", name="sl_tv", fmt="0.00")
    L("Tension steel", "pt", "=100*{sl_At}/(1000*{sl_d})", "%", "", "", "", name="sl_pt", fmt="0.00")
    L("Concrete shear strength", "τc", "=0.85*SQRT(0.8*{fck})*(SQRT(1+5*MAX(1,0.8*{fck}/(6.89*{sl_pt})))-1)/(6*MAX(1,0.8*{fck}/(6.89*{sl_pt})))", "MPa", "formula behind Table 19", f"{IS} Table 19; SP-24", "", name="sl_tc", fmt="0.00")
    L("Slab without links", "", '=IF({sl_tv}<=1.3*{sl_tc},"OK","CHECK")', kind="check", source=f"{IS} 40.2.1.1 (k = 1.30 for D up to 150 mm)")
    b.section(ws, "Deflection of the 6 m × 6 m panels")
    L("Largest deflection of the shell model", "Δ", max(r["deflection_mm"] for r in normal), "mm", "D + L, panel centre from its edges, stiffness 0.25 EIg", "tools/extract_design_demands.py; factor of IS 16700:2023 Table 5, p. 7", "The factor 0.25 already stands for cracking", name="sl_D", fmt="0.0")
    L("Creep coefficient", "θ", 1.6, "-", "loaded at 28 days", f"{IS} 6.2.5.1", "", name="sl_cr", kind="edit", fmt="0.0")
    L("Part of the live load that stays", "ψ", 0.3, "-", "", CHOICE + "; same part as in the seismic weight", "", name="sl_ps", kind="edit", fmt="0.0")
    L("Permanent part of the load", "", "=({sl_ws}-(1-{sl_ps})*{wl})/{sl_ws}", "-", "", "", "", name="sl_pm", fmt="0.00")
    L("Final deflection", "Δ∞", "={sl_D}*({sl_pm}*(1+{sl_cr})+1-{sl_pm})", "mm", "Δ [p (1 + θ) + 1 - p]", f"{IS} Annex C (simplified)", "", name="sl_Df", fmt="0.0")
    L("Final deflection within l/250", "", '=IF({sl_Df}<={sl_l}/250,"OK","CHECK")', kind="check", source=f"{IS} 23.2 (a)")
    L("Deflection after partitions and finishes", "", "={sl_D}*({sl_pm}*{sl_cr}+1-{sl_pm})", "mm", "Δ [p θ + 1 - p]", f"{IS} 23.2 (b)", "", name="sl_Da", fmt="0.0")
    L("Within l/350 and 20 mm", "", '=IF({sl_Da}<=MIN({sl_l}/350,20),"OK","CHECK")', kind="check", source=f"{IS} 23.2 (b)")
    L("Span to depth ratio", "l/d", "={sl_l}/{sl_d}", "-", "", "", "Second check, without calculation of deflections", name="sl_ld", fmt="0.0")
    L("Steel stress at service load", "fs", "=0.58*{fy}*MAX({sl_Mp0},{sl_Mp1},{sl_Mp2})/{sl_Rb}", "MPa", "0.58 fy As,req/As,prov, moments in place of areas", f"{IS} Fig. 4", "", name="sl_fs", fmt="0")
    L("Modification factor", "MF", "=MIN(2,1/(0.225+0.00322*{sl_fs}+0.625*LOG10(100*{sl_Ab}/(1000*{sl_d}))))", "-", "1/(0.225 + 0.00322 fs + 0.625 log pt)", "Curve of IS 456 Fig. 4 as formula (SP-24)", "", name="sl_mf", fmt="0.00")
    L("Allowed span to depth ratio", "", "=26*{sl_mf}", "-", "26 MF", f"{IS} 23.2.1, 24.1", "", name="sl_la", fmt="0.0")
    L("Span to depth rule", "", '=IF({sl_ld}<={sl_la},"OK","REVIEW")', kind="check", source=f"{IS} 23.2.1", why="REVIEW: the simple rule asks for a thicker slab; the calculated deflection above governs")
    b.section(ws, "Free edges at the lift shafts")
    b.note(ws, "The slab between the core walls (x = 8 to 16 m, y = 6 to 12 m) ends free at both lift shafts. The model has no trimmer beam there, so the edge strip spans 5.4 m between the two lintel lines.")
    L("Moment over the walls", "M-", "={sl_w}*({sl_l}/1000)^2/12", "kN m/m", "wu l²/12, held by the 600 mm walls", "Statics, one-way strip", "", name="sf_Mn", fmt="0.0")
    L("Moment in the span", "M+", "={sl_w}*({sl_l}/1000)^2/16", "kN m/m", "wu l²/16, between both limits 1/24 (fixed) and 1/8 (free)", "Statics; " + CHOICE, "", name="sf_Mp", fmt="0.0")
    L("Bar diameter of the edge strip", "φ", 12, "mm", "", CHOICE, "", name="sf_b", kind="edit")
    L("Bar spacing of the edge strip", "s", 125, "mm", "", CHOICE, "Top and bottom, strip 1.5 m wide", name="sf_s", kind="edit")
    L("Steel", "As", "=PI()/4*{sf_b}^2*1000/{sf_s}", "mm²/m", "", "", "", name="sf_A", fmt="0")
    L("Moment capacity", "MR", "={fyd}*{sf_A}*({hs}-{sl_c}-{sf_b}/2)*(1-{sf_A}*{fy}/(1000*({hs}-{sl_c}-{sf_b}/2)*{fck}))/10^6", "kN m/m", "", f"{IS} G-1.1 (b)", "", name="sf_R", fmt="0.0")
    L("Strength of the edge strip", "", '=IF(MAX({sf_Mn},{sf_Mp})<={sf_R},"OK","CHECK")', kind="check", source=f"{IS} 38.1")
    L("Deflection of the free edge", "Δ", max(r["deflection_mm"] for r in shaft), "mm", "D + L, middle of the edge from its ends", "tools/extract_design_demands.py", "", name="sf_D", fmt="0.0")
    L("Final deflection", "Δ∞", "={sf_D}*({sl_pm}*(1+{sl_cr})+1-{sl_pm})", "mm", "", f"{IS} Annex C (simplified)", "", name="sf_Df", fmt="0.0")
    L("Final deflection within l/250", "", '=IF({sf_Df}<={sl_l}/250,"OK","REVIEW")', kind="check", source=f"{IS} 23.2 (a)", why="REVIEW: add a trimmer beam at x = 8 m and x = 16 m (below) and put it in the model")
    b.section(ws, "Trimmer beam proposed at both lift shafts")
    L("Width and depth", "b", 300, "mm", "", CHOICE, "", name="tr_b", kind="edit")
    L("", "D", 450, "mm", "", CHOICE, "", name="tr_D", kind="edit")
    L("Width of slab carried", "", 2.0, "m", "half of the 4 m to the web of pier P2", "Statics", "", name="tr_w", kind="edit", fmt="0.0")
    L("Design load", "wu", "={sl_w}*{tr_w}+{gD1}*{gc}*{tr_b}*({tr_D}-{hs})/10^6", "kN/m", "slab + own weight", "", "", name="tr_q", fmt="0.0")
    L("Moment", "Mu", "={tr_q}*({sl_l}/1000)^2/8", "kN m", "wu l²/8", "Statics, no end restraint counted", "", name="tr_M", fmt="0.0")
    L("Effective depth", "d", "={tr_D}-{cov_b}-10-10", "mm", "", "", "", name="tr_d", fmt="0")
    L("Steel needed", "As", "=0.5*{fck}/{fy}*(1-SQRT(1-4.6*{tr_M}*10^6/({fck}*{tr_b}*{tr_d}^2)))*{tr_b}*{tr_d}", "mm²", "", f"{IS} G-1.1 (b)", "", name="tr_A", fmt="0")
    L("Bars 20 mm", "n", 3, "-", "", CHOICE, "Bottom; 2-T16 top", name="tr_n", kind="edit")
    L("Trimmer strength", "", '=IF({tr_n}*PI()*100>={tr_A},"OK","CHECK")', kind="check", source=f"{IS} 38.1")
    L("Span to depth ratio", "", '=IF({sl_l}/{tr_d}<=20,"OK","CHECK")', kind="check", source=f"{IS} 23.2.1 (simply supported, 20)")


WALL_CONTACT = {"X": 40.0, "Y": 24.0}


def diaphragm(b, d):
    ws = b.sheet("Diaphragm", "13  Floors as diaphragms", "Is the rigid floor allowed, what force passes from the trusses through the floor to the core, and which slab and tie steel does it need.", columns=[("", 11)] * 30, tab="00B894")
    from openpyxl.utils import get_column_letter
    for i, width in enumerate((44, 12, 14, 11, 34, 38, 46), 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    big = lambda m, a: f'=SUMPRODUCT(MAX((<RigidFloor.m>={m})*(<RigidFloor.a>="{a}")*<RigidFloor.r>))'                     # noqa: E731
    b.section(ws, "Rigid floor assumption")
    b.note(ws, "A floor may be taken as rigid when, with its real in-plane stiffness, no point moves more than 10 % further than with the rigid floor (NBC 105:2025 2.2.4 D, p. 14). The same storey forces were applied to both models with tools/check_rigid_floor.py; the table at the end of this sheet has every floor.")
    for m, text in ((1, "gross slab stiffness"), (0.5, "half of the gross stiffness")):
        for a in "XY":
            name = f"rf_{'g' if m == 1 else 'h'}{a}"
            L(f"Largest ratio, {text}, {a}", "", big(m, a), "-", "displacement with the slab / with the rigid floor", "tools/check_rigid_floor.py", "", name=name, fmt="0.000")
            L("Rigid floor allowed", "", f'=IF({{{name}}}<=1.1,"OK","REVIEW")', kind="check", source=f"{N} 2.2.4 D, p. 14", why="REVIEW: only floor 1 in X passes 1.10, at the core walls, by 0.3 mm; the forces at the truss floors are corrected below" if a == "X" else "")
    b.section(ws, "Force from the slab to the core walls at the floors where it is large")
    L("Slab reinforcement in each direction, both faces", "Ah", "={sl_Ab}+{sl_At}", "mm²/m", "bars of sheet Slab", "", "", name="df_A", fmt="0")
    L("Extra bars at floors 1 and 22 to 25: diameter", "φ", 12, "mm", "", CHOICE, "In each direction, beside the bars of sheet Slab, because bending uses those", name="df_b", kind="edit")
    L("Spacing", "s", 150, "mm", "", CHOICE, "", name="df_s", kind="edit")
    L("Area", "", "=PI()/4*{df_b}^2*1000/{df_s}", "mm²/m", "", "", "", name="df_x", fmt="0")
    L("Concrete part", "τc", "={sl_tc}", "MPa", "", f"{IS} Table 19", "", name="df_tc", fmt="0.00")
    L("Shear strength of the slab in its plane", "", "={df_tc}+0.87*{fyv}*{df_x}/(1000*{hs})", "MPa", "τc + 0.87 fy As/(s t), extra bars only", f"{AA} Eq. 5.2.4, p. 77, for the floor taken as a flat wall", "NBC 105:2025 gives no strength formula for floors; the wall rule is used", name="df_R", fmt="0.00")
    L("Upper limit of the stress", "", "=0.62*SQRT({fck})", "MPa", "0.62 √fck", f"{AA} 5.2.3, p. 77", "", name="df_up", fmt="0.00")
    L("Peak to mean shear flow along the walls", "", 1.4, "-", "largest joint force / mean, web of P2, floor 25", "Joint table of tools/check_rigid_floor.py", "", name="df_pk", fmt="0.0")
    forces = {(r["floor_model"], r["direction"], int(r["floor"])): r for r in d["Rigid_Floor_Forces"]}
    moved = {(int(r["floor"]), r["family"]): r for r in d["Diaphragm"]}
    rows = []
    for a in "XY":
        for floor in (1, 22, 23, 24, 25):
            r, s, h = (forces[m, a, floor] for m in ("RIGID", "SLAB_1", "SLAB_0p5"))
            above = forces.get(("RIGID", a, floor + 1), {"wall_storey_shear_kN": 0.0})
            w = moved[floor, "SHEAR WALL"]
            rows.append(dict(a=a, f=floor, W=max(w[f"F{a.lower()}_kN_E{a}"], w[f"F{a.lower()}_kN_ETH"]), Rs=abs(r["wall_storey_shear_kN"] - above["wall_storey_shear_kN"]), S=abs(s["wall_from_slab_kN"]), Sh=abs(h["wall_from_slab_kN"]),
                             B=abs(s["wall_from_beam_kN"]), Bh=abs(h["wall_from_beam_kN"]), len=WALL_CONTACT[a], cR=abs(r["column_storey_shear_kN"]), cS=abs(s["column_storey_shear_kN"])))
    c = [dict(key="a", head="Direction", width=44), dict(key="f", head="Floor", fmt="0"), dict(key="W", head="Force that changes between floor and walls, rigid floor", unit="kN, spectrum or history", fmt="#,##0"),
         dict(key="Rs", head="Same, static comparison", unit="kN", fmt="#,##0"), dict(key="S", head="Slab to walls, slab model", unit="kN, static", fmt="#,##0"), dict(key="Sh", head="Slab to walls, half stiffness", unit="kN, static", fmt="#,##0"),
         dict(key="B", head="Beams to walls, slab model", unit="kN, static", fmt="#,##0"), dict(key="Bh", head="Beams to walls, half", unit="kN, static", fmt="#,##0"), dict(key="len", head="Contact length", unit="m", fmt="0"),
         dict(key="V", head="Design force from the slab", unit="kN", fmt="#,##0", formula="=1.2*[W]*MAX([S],[Sh])/[Rs]"), dict(key="t", head="Mean stress", unit="MPa", fmt="0.00", formula="=[V]/([len]*{hs})"), dict(key="tp", head="Peak stress", unit="MPa", fmt="0.00", formula="={df_pk}*[t]"),
         dict(key="ok", head="Slab shear", kind="check", check="Shear of the slab at the core walls", source=f"{N} 2.2.4 B, C, E, p. 13-14; {AA} 5.2, p. 76-77", formula='=IF([tp]<=MIN({df_R},{df_up}),"OK","CHECK")'),
         dict(key="cR", head="Column shear of the storey, rigid", unit="kN, static", fmt="#,##0"), dict(key="cS", head="Column shear, slab model", unit="kN, static", fmt="#,##0"), dict(key="cq", head="Ratio", fmt="0.00", formula="=[cS]/[cR]")]
    b.table(ws, "FloorForces", c, rows, filters=False)
    b.note(ws, "Design force = 1.2 × spectrum or time-history force of the rigid model × share that enters through the slab in the slab model. The factor 1.2 belongs to the inertia force in 2.2.4 E; it is applied to the whole transfer here. Contact length: both faces of the walls along y = 6 and 12 m "
               "(12 m outside, 8 m inside each) for X, the three webs (6 m outside, 2 × 6 m at P2) for Y.", width=12)
    b.section(ws, "Columns of the truss storeys with the real floor")
    b.note(ws, "Second effect of the rigid floor: with the real slab the columns of storeys 22 to 25 carry 1.3 to 2.2 times the shear of the rigid model, because the slab gives way and the columns take the difference. Their use from sheet Columns is raised by this ratio.", width=12)
    ratio = lambda a: f'SUMIFS(<FloorForces.cq>,<FloorForces.f>,[s],<FloorForces.a>,"{a}")'                                   # noqa: E731
    b.table(ws, "TrussStoreys", [dict(key="n", head="Columns of storey"), dict(key="s", head="Storey", fmt="0"), dict(key="u", head="Largest use, rigid floor", fmt="0.00", formula="=SUMPRODUCT(MAX((<Columns.storey>=[s])*<Columns.U>))"),
                                 dict(key="q", head="Shear ratio slab / rigid", fmt="0.00", formula=f"=MAX({ratio('X')},{ratio('Y')})"), dict(key="r", head="Raised use", unit="gravity part raised too", fmt="0.00", formula="=[u]*MAX(1,[q])"),
                                 dict(key="ok", head="Columns with the real floor", kind="check", check="Columns of the truss storeys with the real floor stiffness", source=f"{N} 2.2.4 C, p. 13; {IS} 39.6", formula='=IF([r]<=1,"OK","REVIEW")')],
            [dict(n=f"storey {k}", s=k) for k in (22, 23, 24, 25)], filters=False)
    b.note(ws, "The final model of the thesis should use the slab stiffness at these floors: the walls get 24 to 39 % less force there than the rigid floor sends to them, the columns more.", width=12)
    b.section(ws, "Inertia force of each floor")
    top = max((r for r in d["Diaphragm"] if r["family"] == "APPLIED_AT_FLOOR"), key=lambda r: max(r["Fx_kN_EX"], r["Fy_kN_EY"]))
    L("Largest inertia force of a floor", "Fi", max(top["Fx_kN_EX"], top["Fy_kN_EY"]), "kN", f"floor {int(top['floor'])}", "Spectrum run, change of the storey shear", "", name="df_F", fmt="#,##0")
    L("Demand on the connection to the walls and columns", "", "=1.2*{df_F}", "kN", "1.2 Fi", f"{N} 2.2.4 E, p. 14", "", name="df_Fd", fmt="#,##0")
    L("Strength with the ordinary bars along the three webs", "", "=({df_tc}+0.87*{fyv}*{sl_At}/(1000*{hs}))*24*{hs}", "kN", "(τc + 0.87 fy As/(s t)) L t, top bars only", f"{AA} Eq. 5.2.4, p. 77", "", name="df_Fr", fmt="#,##0")
    L("Connection of an ordinary floor", "", '=IF({df_Fd}<={df_Fr},"OK","CHECK")', kind="check", source=f"{N} 2.2.4 E, p. 14")
    b.section(ws, "Ties along the braced bays")
    b.note(ws, "Statics: the horizontal part of a diagonal force must pass along the beam of its bay. The rigid floor hides this axial force, so the beams of floors 22 to 25 need tie steel beyond the bending steel. The slab model shows how the slab shares it: the beams carry at most "
               f"{max(max(r['beam_X_axial_kN'], r['beam_Y_axial_kN']) for r in d['Rigid_Floor_Forces']):,.0f} kN there. The ties below take the whole force.", width=12)
    L("Horizontal part", "cos θ", "=6/SQRT(6^2+{h}^2)", "-", "", "Geometry of the bays", "", name="ti_c", fmt="0.000")
    L("Tie bars 25 mm in each braced bay", "n", 10, "-", "", CHOICE, "Five beside the top bars, five beside the bottom bars, continuous through the joints", name="ti_n", kind="edit")
    L("Tie strength", "", "={ti_n}*PI()/4*25^2*{fyd}/1000", "kN", "n As 0.87 fy", f"{IS} 38.1", "", name="ti_R", fmt="#,##0")
    bays = sorted({(bay_name(r["bay"]), int(r["storey"]), TRUSSES[r["family"]]) for r in d["Braces"]}, key=lambda k: (k[1], k[2], k[0]))
    pick = lambda k: f"SUMPRODUCT(MAX((<Braces.bay>=[bay])*(<Braces.storey>=[storey])*<Braces.{k}>))"                         # noqa: E731
    c = [dict(key="bay", head="Bay (x, y of the two grid points, m)", fmt="@"), dict(key="storey", head="Storey", fmt="0"), dict(key="name", head="Truss"),
         dict(key="N", head="Largest diagonal force", unit="kN", fmt="#,##0", formula=f"=MAX({pick('Nc')},{pick('Nt')})"), dict(key="H", head="Tie force", unit="kN", fmt="#,##0", formula="={ti_c}*[N]"),
         dict(key="As", head="Steel needed", unit="mm²", fmt="#,##0", formula="=[H]*1000/{fyd}"), dict(key="ok", head="Tie", kind="check", check="Tie steel of the braced bays", source=f"{N} 2.2.4 B, p. 13; {IS} 38.1", formula='=IF([H]<={ti_R},"OK","CHECK")'),
         dict(key="Ha", head="Tie force at 2.75 E", unit="kN", fmt="#,##0", formula=f"={{ti_c}}*{pick('Na')}"), dict(key="Aa", head="Steel at 2.75 E", unit="mm²", fmt="#,##0", formula="=[Ha]*1000/{fyd}")]
    b.table(ws, "Ties", c, [dict(bay=k, storey=s, name=t) for k, s, t in bays], filters=False)
    b.section(ws, "Displacements with the rigid floor and with the slab")
    c = [dict(key="m", head="In-plane stiffness of the slab", unit="× gross", fmt="0.0"), dict(key="a", head="Direction"), dict(key="floor", head="Floor", fmt="0"), dict(key="z", head="Level", unit="m", fmt="0.0"), dict(key="u", head="Mean displacement, rigid floor", unit="mm", fmt="0.00"),
         dict(key="us", head="Mean displacement, slab", unit="mm", fmt="0.00"), dict(key="r", head="Largest ratio", fmt="0.000"), dict(key="x", head="at x", unit="m", fmt="0.0"), dict(key="y", head="at y", unit="m", fmt="0.0"),
         dict(key="ok", head="≤ 1.10", formula='=IF([r]<=1.1,"yes","no")')]
    b.table(ws, "RigidFloor", c, [dict(m=float(r["membrane_factor"]), a=r["direction"], floor=int(r["floor"]), z=r["z_m"], u=r["rigid_mean_mm"], us=r["slab_mean_mm"], r=r["largest_ratio"], x=r["at_x_m"], y=r["at_y_m"]) for r in d["Rigid_Floor_Check"]])


def load_path(b, d):
    ws = b.sheet("Load_Path", "14  Gravity load path", "How each load passes from the slab to beams, columns, walls and lintels and down to the supports at 1.0 D + 1.0 L.", columns=[("", 12)] * 20, tab="257DE0")
    ws.column_dimensions["A"].width = 26
    b.note(ws, "Recorder Load_Path_Summary of the gravity run (components/shared/component_transfer.py): each load pattern was solved alone on the loaded structure. Positive: force passed down to these joints. Negative: the element takes load away from them, for example a beam that hangs its own weight on the columns.", width=14)
    rows = [r for r in d["Gravity_Sources"] if r["load_source"] not in ("SUM OF SOURCES", "SOLVED GRAVITY STATE")]
    keys = (("A", "applied_kN", "Load applied"), ("sb", "floor_to_beam_joints_kN", "Floor to beams"), ("sc", "floor_to_column_joints_kN", "Floor to columns"), ("sw", "floor_to_shear_wall_joints_kN", "Floor to walls"), ("sl", "floor_to_lintel_joints_kN", "Floor to lintels"),
            ("sr", "floor_to_brace_joints_kN", "Floor to braces"), ("bc", "beam_to_column_joints_kN", "Beams to columns"), ("bw", "beam_to_shear_wall_joints_kN", "Beams to walls"), ("C", "base_in_column_kN", "Base, columns"), ("W", "base_in_shear_wall_kN", "Base, walls"))
    c = [dict(key="load", head="Load", width=26)] + [dict(key=k, head=h, unit="kN", fmt="#,##0") for k, _, h in keys]
    c += [dict(key="dir", head="Straight to the supports", unit="kN", fmt="#,##0", formula="=[A]-[C]-[W]"), dict(key="pc", head="Columns", unit="% of base", fmt="0 %", formula="=[C]/([C]+[W])"), dict(key="pw", head="Walls", unit="% of base", fmt="0 %", formula="=[W]/([C]+[W])")]
    b.table(ws, "Sources", c, [dict(load=r["load_source"].capitalize(), **{k: r[name] for k, name, _ in keys}) for r in rows], filters=False)
    ws.column_dimensions["C"].width = 14
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    L("Sum of all loads", "ΣA", "=SUM(<Sources.A>)", "kN", "", "", "", name="lp_A", fmt="#,##0")
    L("Load at the base", "", "=SUM(<Sources.C>)+SUM(<Sources.W>)+SUM(<Sources.dir>)", "kN", "", "", "", name="lp_B", fmt="#,##0")
    L("Reactions found by OpenSees", "ΣR", "={Rtot}", "kN", "", "", "", name="lp_R", fmt="#,##0")
    L("Balance", "", '=IF(MAX(ABS({lp_A}-{lp_R}),ABS({lp_B}-{lp_R}))<1,"OK","CHECK")', kind="check", source="Statics")
    b.note(ws, "Balance alone proves nothing about the path. Two further checks follow: the slab weight that arrives at each element family, and the live load of every support against its tributary area.", width=14)
    b.section(ws, "Live load of every support against its tributary area")
    area = {}
    for x0, y0 in ((-6, 6), (0, 0), (0, 6), (0, 12), (6, 0), (6, 12), (12, 0), (12, 12), (18, 0), (18, 6), (18, 12), (24, 6)):
        for x, y in ((x0, y0), (x0 + 6, y0), (x0, y0 + 6), (x0 + 6, y0 + 6)):
            area[x, y] = area.get((x, y), 0.0) + 9.0
    rows = [dict(p=f"({r['x_m']:g}, {r['y_m']:g})", m=r["member"].capitalize(), area=area.get((r["x_m"], r["y_m"]), 0.0), L=r["Fz_kN_L"], D=r["Fz_kN_D"]) for r in d["Supports"] if r["member"] == "COLUMN"]
    c = [dict(key="p", head="Support (x, y)", fmt="@"), dict(key="m", head="Member"), dict(key="area", head="Tributary area of one floor", unit="m²", fmt="0.0"), dict(key="Lh", head="Live load by hand", unit="kN", fmt="#,##0", formula="={wl}*[area]*{ns}"),
         dict(key="L", head="Live load of the model", unit="kN", fmt="#,##0"), dict(key="q", head="Model / hand", fmt="0.00", formula="=[L]/[Lh]"), dict(key="D", head="Dead load of the model", unit="kN", fmt="#,##0")]
    b.table(ws, "Tributary", c, rows, filters=False)
    L("Columns, by hand", "", "=SUM(<Tributary.Lh>)", "kN", "", "", "", name="lp_h", fmt="#,##0")
    L("Columns, model", "", "=SUM(<Tributary.L>)", "kN", "", "", "", name="lp_m", fmt="#,##0")
    L("Difference", "", "={lp_m}/{lp_h}-1", "-", "", "", "", name="lp_d", fmt="0.0%")
    L("Columns within 15 % of the tributary load", "", '=IF(ABS({lp_d})<=0.15,"OK","REVIEW")', kind="check", source="Statics, comparison of two methods")
    for text in ("Single columns differ more than the sum: the beams (600 × 800), the belt and the cap truss even out the shortening of neighbouring columns, so a heavily loaded column gives load to a lightly loaded one. The corner columns carry about 1.5 times their tributary load, the columns at (0, 6) and (0, 12) about 0.8 times.",
                 "Element-to-element and joint-to-joint forces of every node are in the recorder tables Floor_Load_Path and Joint_Transfer of the gravity, ESM, spectrum and time-history runs; sheet Sources lists the files."):
        b.note(ws, text, width=14)


def foundation(b, d):
    ws = b.sheet("Foundation", "15  Foundation", "Loads for the foundation design and the soil strength that a raft would need. The project has no soil report, so the result is a requirement, not a design.", columns=[("", 12)] * 24, tab="F47230")
    from openpyxl.utils import get_column_letter
    for i, width in enumerate((44, 12, 14, 11, 36, 38, 46), 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    L = lambda *a, **k: b.line(ws, *a, **k)                                                                                  # noqa: E731
    b.section(ws, "Overturning at the base")
    for a in "XY":
        L(f"Overturning moment, {a}", "M", f"=SUMPRODUCT(<Storeys.mrsm_shear_scaled_kN_{a}>,<Storeys.height_m>)", "kN m", "Σ Vi hi of the scaled spectrum (upper bound: modal signs neglected)", "Sheet Storeys", "", name=f"fo_M{a}", fmt="#,##0")
    b.section(ws, "Raft, trial")
    L("Length in X", "B", 44, "m", "building 36 m + 4 m on each side", CHOICE, "", name="fo_B", kind="edit", fmt="0.0")
    L("Width in Y", "L", 28, "m", "building 18 m + 5 m on each side", CHOICE, "", name="fo_L", kind="edit", fmt="0.0")
    L("Thickness", "t", 2.5, "m", "", CHOICE, "", name="fo_t", kind="edit", fmt="0.0")
    L("Weight of the raft", "", "={fo_B}*{fo_L}*{fo_t}*25", "kN", "25 kN/m³", f"{IS} 19.2.1", "", name="fo_W", fmt="#,##0")
    L("Pressure under D + L", "q", "=({Gtot}+{fo_W})/({fo_B}*{fo_L})", "kPa", "(D + L + raft)/(B L)", f"{N} Eq. 3.7 (1), 3.7, p. 21", "", name="fo_q", fmt="0")
    for a, width in (("X", "fo_B"), ("Y", "fo_L")):
        other = "fo_L" if a == "X" else "fo_B"
        L(f"Edge pressure with earthquake {a}", "qmax", f"=({{Whand}}+{{fo_W}})/({{fo_B}}*{{fo_L}})+0.7*{{fo_M{a}}}*6/({{{other}}}*{{{width}}}^2)", "kPa", "N/A + 0.7 M/Z, D + 0.3 L", f"{N} Eq. 3.7 (1), 3.7, p. 21", "", name=f"fo_q{a}", fmt="0")
        L(f"Least edge pressure, 0.7 D - 0.7 E, {a}", "qmin", f"=0.7*({{Dtot}}+{{fo_W}})/({{fo_B}}*{{fo_L}})-0.7*{{fo_M{a}}}*6/({{{other}}}*{{{width}}}^2)", "kPa", "0.7 N/A - 0.7 M/Z", f"{N} Eq. 3.7 (1), 3.7, p. 21", "Below zero: part of the raft lifts", name=f"fo_n{a}", fmt="0")
        L(f"No uplift of the raft, {a}", "", f'=IF({{fo_n{a}}}>=0,"OK","REVIEW")', kind="check", source=f"{N} 3.7, p. 21")
    L("Allowable soil pressure that is needed", "", "=MAX({fo_q},MAX({fo_qX},{fo_qY})/1.5)", "kPa", "gravity, or earthquake / 1.5", f"{N} 3.8, p. 21 (up to 50 % more with earthquake)", "", name="fo_need", fmt="0")
    L("Allowable soil pressure of the site", "", "not known", "kPa", "", "PROJECT INPUT REQUIRED: soil report", "Type a number here", name="fo_have", kind="edit")
    L("Bearing", "", '=IF(ISNUMBER({fo_have}),IF({fo_have}>={fo_need},"OK","CHECK"),"REVIEW")', kind="check", source="Soil report needed", why="With ordinary firm soil (150 to 250 kPa) a raft alone will not do; piles or a piled raft are the probable solution")
    b.section(ws, "Piles, trial")
    L("Working load of one pile", "Q", 5000, "kN", "for example 1.2 m bored pile", "ASSUMPTION, to be replaced by the soil report", "", name="fo_Q", kind="edit", fmt="#,##0")
    L("Piles for D + L", "n", "=ROUNDUP(({Gtot}+{fo_W})/{fo_Q},0)", "-", "", "", "Without group effects and without earthquake", name="fo_np", fmt="0")
    b.section(ws, "Punching of the raft")
    L("Effective depth", "d", "={fo_t}*1000-100", "mm", "", "", "", name="fo_d", fmt="#,##0")
    L("Largest column load", "Pu", "=MAX(<SupportLoads.cu>)", "kN", "largest of the factored combinations, columns", "", "", name="fo_P", fmt="#,##0")
    L("Perimeter at d/2", "bo", "=4*(1100+{fo_d})", "mm", "column 1100 mm (smaller size)", f"{IS} 31.6.1", "", name="fo_bo", fmt="#,##0")
    L("Shear stress", "τv", "={fo_P}*1000/({fo_bo}*{fo_d})", "MPa", "Pu/(bo d), soil pressure inside neglected", f"{IS} 31.6.2.1", "", name="fo_tv", fmt="0.00")
    L("Limit", "τc", "=0.25*SQRT({fck})", "MPa", "0.25 √fck", f"{IS} 31.6.3.1", "", name="fo_tc", fmt="0.00")
    L("Punching at the columns", "", '=IF({fo_tv}<={fo_tc},"OK","CHECK")', kind="check", source=f"{IS} 31.6.3")
    b.section(ws, "Ties between separate footings or pile caps")
    L("Largest vertical load under seismic conditions", "", "=MAX(<SupportLoads.s2>)", "kN", "D + 0.3 L + E", "", "", name="fo_t1", fmt="#,##0")
    L("Tie force", "", "=0.1*{fo_t1}", "kN", "10 % of the larger load, tension and compression", f"{N} 2.2.5 B, p. 14", "Only if the foundation is not one raft", name="fo_t2", fmt="#,##0")
    L("Tie steel", "As", "={fo_t2}*1000/{fyd}", "mm²", "", f"{IS} 38.1", "", name="fo_ts", fmt="#,##0")
    b.section(ws, "Reactions of the 32 supports")
    b.note(ws, "The model holds 32 supports (18 columns and 14 wall points). The walls also have 44 mesh points at the base that are not supports. Whether the foundation holds the wall line along its whole length is an open question: with supports at the wall points only, the walls take 71 % of the base shear, with the whole line held 80 % "
               "(docs/validation, base condition study). A raft or a pile cap under the core holds the whole line.", width=12)
    rows = [dict(p=f"({r['x_m']:g}, {r['y_m']:g})", m=r["member"].capitalize(), **{f"F_{e}": r[f"Fz_kN_{e}"] for e in LOADS}) for r in d["Supports"]]
    c = [dict(key="p", head="Support (x, y)", fmt="@"), dict(key="m", head="Member")] + raw("F", "Fz", "kN", fmt="#,##0")
    c += [dict(key="s1", head="D + L", unit="kN", fmt="#,##0", formula="=[F_D]+[F_L]"), dict(key="s2", head="D + 0.3 L + E", unit="kN", fmt="#,##0", formula=f"=[F_D]+{{lam}}*[F_L]+{quake('F')}"),
          dict(key="s3", head="0.9 D - E", unit="kN", fmt="#,##0", formula=f"={{gD3}}*[F_D]-{quake('F')}"), dict(key="cu", head="Largest factored, columns", unit="kN", fmt="#,##0", formula=f'=IF([m]="Column",MAX({{gD1}}*[F_D]+{{gL1}}*[F_L],[s2]),0)'),
          dict(key="up", head="Tension at the support", formula='=IF([s3]<0,"yes","no")')]
    b.table(ws, "SupportLoads", c, rows, filters=False)
    b.note(ws, "Tension at a wall support does not mean that the building overturns: the core walls work in pairs through the lintels. The raft or the pile cap must be strong enough to spread these forces, and the wall bars must be anchored for the tension (sheets Wall_Bars and Piers).", width=12)
