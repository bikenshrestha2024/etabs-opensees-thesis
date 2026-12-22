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
            dict(key="RZ_percent", head="Mass RZ", unit="%", fmt="0.00"), dict(key="cx", head="Sum X", unit="%", fmt="0.0", formula="=SUM(B$ROW0:[UX_percent])")]
    modes = d["Modes"]
    top = b.next_row[ws.title]
    letters = "ABCDEFG"
    cols[5]["formula"] = f"=SUM($C${top + 2}:[UX_percent])"
    cols.append(dict(key="cy", head="Sum Y", unit="%", fmt="0.0", formula=f"=SUM($D${top + 2}:[UY_percent])"))
    assert len(cols) == len(letters)
    b.table(ws, "Modes", cols, modes, filters=False)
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
    first = b.next_row[ws.title] + 2
    last = first + len(d["Storeys"]) - 1
    b.tables["Storeys"] = (ws.title, {}, first, last)
    order = [k["key"] for k in c]
    from openpyxl.utils import get_column_letter as col
    fx, fy = col(order.index("FX") + 1), col(order.index("FY") + 1)
    c += [dict(key="VesmX", head="ESM shear X", unit="kN", formula=f"=SUM({fx}[r]:{fx}${last})"), dict(key="VesmY", head="ESM shear Y", unit="kN", formula=f"=SUM({fy}[r]:{fy}${last})")]
    for a in "XY":
        c += [dict(key=f"mrsm_shear_scaled_kN_{a}", head=f"MRSM shear {a}, scaled", unit="kN"), dict(key=f"ltha_shear_kN_{a}", head=f"LTHA shear {a} / Rμ", unit="kN"),
              dict(key=f"Vd{a}", head=f"Design shear {a}", unit="kN", formula=f"=MAX([mrsm_shear_scaled_kN_{a}],[ltha_shear_kN_{a}])")]
    for a in "XY":
        c += [dict(key=f"mrsm_design_drift_{a}", head=f"MRSM drift {a}", fmt="0.00%"), dict(key=f"ltha_drift_{a}", head=f"LTHA drift {a}", fmt="0.00%"),
              dict(key=f"uls{a}", head=f"ULS drift {a}", fmt='"OK"', kind="check", check=f"ULS drift {a} within 2.5 %", source=f"{N} 5.5.3, p. 37", formula=f'=IF(MAX([mrsm_design_drift_{a}],[ltha_drift_{a}])<=0.025,"OK","CHECK")'),
              dict(key=f"sls{a}", head=f"SLS drift {a} (estimate)", fmt="0.00%", formula=f"=[mrsm_design_drift_{a}]*(0.2/{{Os}})/(1/{{Ou}})"),
              dict(key=f"slsok{a}", head=f"SLS check {a}", kind="check", check=f"SLS drift {a} within 0.6 % (estimate)", source=f"{N} 5.5.3, p. 37", formula=f'=IF([sls{a}]<=0.006,"OK","CHECK")')]
    c += [dict(key="P", head="Gravity above", unit="kN", fmt="#,##0", formula=f"=SUM(F[r]:F${last})")]
    for a in "XY":
        c += [dict(key=f"th{a}", head=f"P-Δ index {a}", fmt="0.000", formula=f"=[P]*[mrsm_design_drift_{a}]/([Vd{a}]*{{Rmu}})")]
    for item in c:
        item.setdefault("width", 10)
        if item.get("formula"):
            item["formula"] = item["formula"].replace("[r]", "ROWNO")
    b.tables.pop("Storeys")
    # whole-column references inside the same table need the letters before the rows are written
    b.tables["Storeys"] = (ws.title, {item["key"]: col(i + 1) for i, item in enumerate(c)}, first, last)
    keep = b.formula

    def with_row(sheet, text, *, row=None, letters=None):
        return keep(sheet, text.replace("ROWNO", str(row)), row=row, letters=letters)
    b.formula = with_row
    b.table(ws, "Storeys", c, sorted(d["Storeys"], key=lambda r: r["storey"]), freeze=1)
    b.formula = keep
    for text in ("ESM force: Fi = V Wi hi^k / Σ Wj hj^k (NBC 105:2025 6.3, p. 39). MRSM: CQC of 30 modes, scaled by 7.5. LTHA: mean of eight pairs divided by Rμ (8.1.3.2, p. 43).",
                 "Drift: ULS design drift = elastic drift × Rμ (5.5.1.1, p. 36). Limits 0.025 at ULS and 0.006 at SLS (5.5.3, p. 37).",
                 "SLS estimate: drift at ULS times (0.20/Ωs)/(1/Ωu). It keeps the cracked ULS stiffness, which is lower than the SLS stiffness of Table 3-1, so it is on the safe side. A separate SLS model run is still required.",
                 "P-Δ index: gravity above × design drift / (Rμ × design shear). P-Delta is already in every analysis (geometric stiffness from D + λL, 8.1.1.3, p. 42), so the index is shown for information."):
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
    L("Earthquake with live load", "U2", "D + λ L ± E", "", "λ = 0.3", f"{N} Eq. 3.6 (3), p. 19-20", "All members")
    L("Earthquake with least gravity", "U3", "0.9 D ± E", "", "", f"{N} Eq. 3.6 (4), p. 19", "Tension in columns and piers, uplift")
    b.section(ws, "Foundation, working stress")
    L("Earthquake", "F2", "(1.1 + 2Z/3) D + λ L ± E", "", "", f"{N} 3.6.3, p. 21", "Foundation design; soil data are not part of the project")
    b.section(ws, "Which analysis may be used")
    L("Equivalent static method, ULS", "", "No", "", "Height above the limit", f"{N} 3.2.1, p. 17", "Reference base shear only")
    L("Modal response spectrum", "", "Yes", "", "30 modes, CQC, 5 % damping", f"{N} 3.2.2, p. 17; 7, p. 40-41", "Design forces, scaled to the reference base shear")
    L("Linear time history", "", "Yes", "", "8 matched pairs, both orientations", f"{N} 8, p. 42-43; 9.3.2, p. 46-47", "Design forces, mean of the pairs")
    L("Nonlinear time history", "", "Yes", "", "Hysteresis, strength loss, P-Delta", f"{N} 9.3, p. 45-48", "Verification of the dampers and of yielding; see sheet NLTHA")
    b.note(ws, "Earthquake demand E of a member = largest of the scaled response spectrum in X, in Y and the time-history mean divided by Rμ. No force of the time history is scaled up: NBC 105:2025 asks for the base shear scaling in 7.5 for the response spectrum only.")


# =========================================================================== beams

GROUPS = {"BXF": "X beams between columns", "BXW": "X beams that end at the core", "BYF": "Y beams between columns", "BYW": "Y beams that end at the core"}


def beam_actions(b, d):
    ws = b.sheet("Beam_Actions", "6a  Beam actions of all 750 spans", "Moments at the support faces and in the span, shears and torsion of every span with the governing combination.", columns=[("", 9)] * 48, tab="00B894")
    rows = []
    for r in d["Beam_Spans"]:
        wall = "WALL" in (r["support_i"], r["support_j"])
        rows.append(dict(r, group=f"B{r['direction']}{'W' if wall else 'F'}", storey=int(r["storey"])))
    c = [dict(key="storey", head="Storey", fmt="0"), dict(key="group", head="Group"), dict(key="line_m", head="Grid line", unit="m"), dict(key="from_m", head="From", unit="m"), dict(key="to_m", head="To", unit="m"),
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
    ws = b.sheet("Beam_Design", "6b  Beam design: flexure, torsion, shear and ductile detailing", "One line for every beam group and storey (100 beams marks for 750 spans). Yellow: bars and links.", columns=[("", 9)] * 52, tab="00B894")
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
