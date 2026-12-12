"""Register of every text-verified source value in components/sections/verified_source_values.py, with its consumer check.

[REF docs/source/tools/build_verified_values_register.py.md]
[REF components/sections/verified_source_values.py]
[REF L068, L091, L006, L046, L057, L092, L069, L079 (see the module for page and table locators)]

Each row: key, canonical value and unit, the number as printed, source L-number and locator, the repo consumer and what it holds, and
MATCH / MISMATCH / BY_CONSTRUCTION / NOT_APPLIED_TO_MODEL. Writes LITERATURE/Components/VERIFIED_SOURCE_VALUES.{csv,md}.
Usage: python tools/build_verified_values_register.py [--check]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import steel02_carreno_reference as car  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

OUT_DIR = ROOT / "LITERATURE" / "Components"
OUT_CSV, OUT_MD = OUT_DIR / "VERIFIED_SOURCE_VALUES.csv", OUT_DIR / "VERIFIED_SOURCE_VALUES.md"
FIELDS = ["Key", "Value", "Unit", "Printed", "Source", "Locator", "Meaning", "Register_rows", "Consumer", "Consumer_value", "Check",
          "Printed_value", "Printed_unit", "Value_basis", "Source_title", "Source_authors", "Source_publication",
          "Source_date", "DOI", "Source_URL", "Cited_pages", "PDF_pages", "Runtime_module_paths",
          "Rechecked_locator", "Rechecked_source_unit", "Recheck_note"]
SOURCE_INDEX = ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv"
LOCATION_CHECKS = OUT_DIR / "VALUE_SOURCE_LOCATION_CHECKS.json"
SOURCE_LINKS = {
    "L006": "https://peer.berkeley.edu/publications/2015-12",
    "L046": "https://peer.berkeley.edu/publications/2017-06",
    "L053": "https://peer.berkeley.edu/publications/2008-08",
    "L072": "https://www.nzsee.org.nz/db/2016/Papers/O-48%20Niroomandi.pdf",
    "L079": "https://eurocodeapplied.com/design/en1992/concrete-design-properties",
}
PAGE_PATTERN = re.compile(
    r"\b(?P<pdf>PDF\s+)?(?:printed\s+)?p(?:p\.?|age(?:s)?)?\.?\s*(?P<page>(?:\d{8}-)?[ivxlcdm]+\b|"
    r"(?:\d{8}-)?\d+(?:\s*[-–−]\s*(?:\d{8}-)?\d+)?(?:\s*,\s*(?:\d{8}-)?\d+(?:\s*[-–−]\s*(?:\d{8}-)?\d+)?)*)",
    re.IGNORECASE,
)
BASIS_PATTERN = re.compile(r"^([A-Z][A-Z0-9_]{3,}):")


def source_index() -> dict:
    """Load the bibliography used by the register. Source IDs must be unique."""
    with SOURCE_INDEX.open(newline="", encoding="utf-8-sig") as source:
        items = list(csv.DictReader(source))
    sources = {item["ID"]: item for item in items}
    if len(sources) != len(items):
        raise ValueError("Duplicate bibliography IDs in the master literature index")
    return sources


def checked_locators() -> dict:
    """Validate the recheck rules and resolve them to concrete value keys."""
    values = {key: vsv.get(key) for key in vsv.keys()}
    locators = {}
    for rule in json.loads(LOCATION_CHECKS.read_text(encoding="utf-8"))["rows"]:
        matches = [key for key in values if fnmatchcase(key, rule["key_pattern"])]
        if not matches:
            raise ValueError(f"Source location rule matches no keys: {rule['key_pattern']}")
        for key in matches:
            if values[key].source != rule["source_id"]:
                raise ValueError(f"Source location rule cites the wrong source for {key}")
            locators.setdefault(key, rule)
    return locators


def citation_fields(value, publication, recheck) -> dict:
    """Carry citation metadata and explicit page strings without inferring PDF offsets."""
    cited, pdf = [], []
    for page in PAGE_PATTERN.finditer(value.locator):
        (pdf if page["pdf"] else cited).append(page["page"])
    doi = publication["DOI"].strip()
    basis = BASIS_PATTERN.match(value.meaning)
    return dict(Printed_value=str(value.printed_value), Printed_unit=value.printed_unit,
                Value_basis=basis[1] if basis else "BASIS_NOT_EXPLICITLY_TAGGED",
                Source_title=publication["Title"], Source_authors=publication["Authors"],
                Source_publication=publication["Journal_or_report"], Source_date=publication["Publication_date_or_status"],
                DOI=doi, Source_URL=f"https://doi.org/{doi}" if doi else SOURCE_LINKS.get(value.source, ""),
                Cited_pages=recheck.get("printed_page", "; ".join(dict.fromkeys(cited))),
                PDF_pages=recheck.get("pdf_page", "; ".join(dict.fromkeys(pdf))),
                Runtime_module_paths="; ".join(_RUNTIME.get(value.key, ())),
                Rechecked_locator=recheck.get("locator", ""),
                Rechecked_source_unit=recheck.get("physical_source_unit", ""),
                Recheck_note=recheck.get("review_note", ""))


def _card(name):
    return json.loads((ROOT / "Material_Catalog" / f"{name}.json").read_text(encoding="utf-8"))


def consumers() -> dict:
    """key -> (consumer description, consumer value in the key's canonical unit, or None)."""
    esfi = _card("PEER_Web_ESFI_Patch")
    wc, ws, fs, wp = esfi["wall_concrete"], esfi["wall_steel"], esfi["fsam"], esfi["parameters"]
    out = {}
    for k in ("E_MPa", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4"):
        out["carreno." + k.replace("_MPa", "")] = ("steel02_carreno_reference.COMMON[" + k + "]", car.COMMON[k])
    for src, key, cd in (("fpc", "fpcc", -1), ("ec0", "epcc", 1), ("Ec", "Ec", 1), ("ft", "ft", 1), ("et", "et", 1), ("xcrnu", "xcrn", 1),
                         ("xcrp", "xcrp", 1), ("ru", "rc", 1), ("rt", "rt", 1)):
        out["peer_b3.concrete." + src] = ("Material_Catalog/PEER_Web_ESFI_Patch.json wall_concrete." + key, cd * wc[key])
    out["peer_b3.steel.fyX"] = ("PEER_Web_ESFI_Patch wall_steel.fyp", ws["fyp"])
    out["peer_b3.steel.Es"] = ("PEER_Web_ESFI_Patch wall_steel.E0", ws["E0"])
    out["peer_b3.steel.byw"] = ("PEER_Web_ESFI_Patch wall_steel.bp", ws["bp"])
    out["peer_b3.steel.bx"] = ("PEER_Web_ESFI_Patch wall_steel.bp", ws["bp"])
    out["peer_b3.steel.R0"] = ("PEER_Web_ESFI_Patch wall_steel.R0", ws["R0"])
    out["peer_b3.steel.A1"] = ("PEER_Web_ESFI_Patch wall_steel.cR1 x R0", ws["cR1"] * ws["R0"])
    out["peer_b3.steel.A2"] = ("PEER_Web_ESFI_Patch wall_steel.cR2", ws["cR2"])
    out["peer_b3.rho.rouXw"] = ("PEER_Web_ESFI_Patch parameters.rho_x", wp["rho_x"])
    out["peer_b3.rho.rouYw"] = ("PEER_Web_ESFI_Patch parameters.rho_y", wp["rho_y"])
    out["peer_b3.fsam.nu"] = ("PEER_Web_ESFI_Patch fsam.nu", fs["nu"])
    out["peer_b3.fsam.alfadow"] = ("PEER_Web_ESFI_Patch fsam.alpha", fs["alpha"])
    out["peer_b3.element.c"] = ("PEER_Web_ESFI_Patch parameters.CoR", wp["CoR"])
    out["peer_b3.element.m"] = ("PEER_Web_ESFI_Patch parameters.fibers", float(wp["fibers"]))
    out["kolozvari2019.fsam.alpha_slender"] = ("PEER_Web_ESFI_Patch fsam.alpha", fs["alpha"])
    # task 9 (2026-12-05): L016 LFSAFE calibration and L006 Appendix C.1 listing against the PEER B.3 wall card
    out["tura2025ii.fsam.interlock_friction"] = ("PEER_Web_ESFI_Patch fsam.nu (PEER 2015/12 B.3 prints 0.8; LFSAFE paper uses 0.40)", fs["nu"], "DIFFERS_DOCUMENTED")
    out["tura2025ii.calib.steel.a2"] = ("PEER_Web_ESFI_Patch wall_steel.cR2 (B.3 card 0.0015; LFSAFE paper and PEER Sec. 3.3.3.2 print 0.15)", ws["cR2"], "DIFFERS_DOCUMENTED")
    out["tura2025ii.calib.et"] = ("PEER_Web_ESFI_Patch wall_concrete.et", wc["et"])
    out["peer2015_12.appC1.steel.cR1"] = ("PEER_Web_ESFI_Patch wall_steel.cR1", ws["cR1"])
    out["peer2015_12.appC1.concrete.et"] = ("PEER_Web_ESFI_Patch wall_concrete.et", wc["et"])
    # documented differences between this paper's calibration and the PEER 2015/12 specimen listing held in the cards
    out["kolozvari2019.fsam.eta_slender"] = ("PEER_Web_ESFI_Patch fsam.nu (PEER 2015/12 prints 0.8)", fs["nu"], "DIFFERS_DOCUMENTED")
    out["kolozvari2019.steel.a2_default"] = ("PEER_Web_ESFI_Patch wall_steel.cR2 (PEER 2015/12 prints 0.0015)", ws["cR2"], "DIFFERS_DOCUMENTED")
    # L107 independently calibrates the planar benchmark for the same specimen as L006 Appendix B.3.
    out["kolozvari2015ii.fsam.eta"] = ("PEER_Web_ESFI_Patch fsam.nu", fs["nu"], "DIFFERS_DOCUMENTED")
    out["kolozvari2015ii.fsam.RW_A15_P10_S78.alpha"] = ("PEER_Web_ESFI_Patch fsam.alpha", fs["alpha"], "DIFFERS_DOCUMENTED")
    out["kolozvari2015ii.steel.a2"] = ("PEER_Web_ESFI_Patch wall_steel.cR2", ws["cR2"], "DIFFERS_DOCUMENTED")
    # PEER Report 2015/12 (L006) values printed in its RW-A15-P10-S78 example match the cards
    out["peer2015_12.fsam.example_RW_A15_P10_S78.nu"] = ("PEER_Web_ESFI_Patch fsam.nu", fs["nu"])
    out["peer2015_12.fsam.example_RW_A15_P10_S78.alfadow"] = ("PEER_Web_ESFI_Patch fsam.alpha", fs["alpha"])
    out["peer2015_12.steel02.a2_elmorsi"] = ("PEER_Web_ESFI_Patch wall_steel.cR2", ws["cR2"])
    # Lopez, Massone and Kolozvari 2022 (L036) E-SFI calibration against the PEER 2015/12 FSAM card (a different element: both kept, never merged)
    out["lopez2022.fsam.eta"] = ("PEER_Web_ESFI_Patch fsam.nu (PEER 2015/12 prints 0.8; E-SFI paper prints 0.35)", fs["nu"], "DIFFERS_DOCUMENTED")
    out["lopez2022.fsam.alpha_flexure_medium"] = ("PEER_Web_ESFI_Patch fsam.alpha (card 0.01; E-SFI paper prints 0.005)", fs["alpha"], "DIFFERS_DOCUMENTED")
    out["lopez2022.steel.R0"] = ("PEER_Web_ESFI_Patch wall_steel.R0", ws["R0"])
    out["lopez2022.steel.a2"] = ("PEER_Web_ESFI_Patch wall_steel.cR2 (card 0.0015; E-SFI paper prints 0.15 except RW2)", ws["cR2"], "DIFFERS_DOCUMENTED")
    out["lopez2022.concrete.et"] = ("PEER_Web_ESFI_Patch wall_concrete.et", wc["et"])
    out["lopez2022.concrete.rt"] = ("PEER_Web_ESFI_Patch wall_concrete.rt", wc["rt"])
    out["lopez2022.concrete.ft_coeff"] = ("PEER_Web_ESFI_Patch wall_concrete.ft / sqrt(f'c)", wc["ft"] / math.sqrt(-wc["fpcc"]))
    out["lopez2022.esfi.c"] = ("PEER_Web_ESFI_Patch parameters.CoR", wp["CoR"])
    # Pacheco et al. 2019 (L086): Table 1 relations against the other registered copies (kE is the documented difference)
    out["pacheco2019.fcm_offset"] = ("en2023.fcm_offset", vsv.value("en2023.fcm_offset"))
    out["pacheco2019.fctm.class_limit"] = ("en2023.fctm_class_limit", vsv.value("en2023.fctm_class_limit"))
    out["pacheco2019.fctm.draft2017.coeff_le_C50"] = ("en2023.fctm_coeff_le_C50", vsv.value("en2023.fctm_coeff_le_C50"))
    out["pacheco2019.fctm.draft2017.coeff_gt_C50"] = ("en2023.fctm_coeff_gt_C50", vsv.value("en2023.fctm_coeff_gt_C50"))
    out["pacheco2019.fctm.ec2008.ln_coeff_gt_C50"] = ("fib2010.fctm.coeff_gt_C50", vsv.value("fib2010.fctm.coeff_gt_C50"))
    out["pacheco2019.Ecm.mc2010.coeff"] = ("fib2010.Ec0", vsv.value("fib2010.Ec0"))
    out["pacheco2019.Ecm.aci.coeff"] = ("ji2023.model.Ec_coeff", vsv.value("ji2023.model.Ec_coeff"))
    out["pacheco2019.Ecm.draft2017.coeff"] = ("en2023.kE_default (published EN 1992-1-1:2023 prints 9500; the 2017 draft prints 10000)", vsv.value("en2023.kE_default"), "DIFFERS_DOCUMENTED")
    # Ruiz et al. 2023 (L087): plain-concrete strains of the prEN 1992-1-1:2022 draft against the published EN 1992-1-1:2023 copies
    for _k, _e in (("eps_c1_coeff", "eps_c1_coeff"), ("eps_c1_cap", "eps_c1_cap"), ("eps_cu1_base", "eps_cu1_base"), ("eps_cu1_coeff", "eps_cu1_coeff"),
                   ("eps_cu1_fcm_ref", "eps_cu1_fcm_ref"), ("eps_cu1_cap", "eps_cu1_cap")):
        out["ruiz2023.plain." + _k] = ("en2023." + _e, vsv.value("en2023." + _e))
    out["ruiz2023.plain.uls_eps_cu"] = ("en2023.eps_cu1_cap (3.5 per mille)", vsv.value("en2023.eps_cu1_cap"))
    out["kolozvari2019.concrete.et"] = ("PEER_Web_ESFI_Patch wall_concrete.et", wc["et"])
    out["kolozvari2019.concrete.ft_coeff"] = ("PEER_Web_ESFI_Patch wall_concrete.ft / sqrt(f'c)", wc["ft"] / math.sqrt(-wc["fpcc"]))
    # nonlinear concrete models read in their primary papers (2026-12-02)
    from components.sections import column_confinement_option as cco
    from components.sections import mander_confinement as mc
    eco = cco.ASSUMPTIONS["eps_co"]
    out["scott1982.peak_strain_coeff"] = ("column_confinement_option.ASSUMPTIONS eps_co", eco)
    out["karthik2011.eps_co_base"] = ("ASSUMPTIONS eps_co 0.002 less f'co/70000 at f'co 24 MPa (Karthik gives 0.00184 at 24 MPa)",
                                      eco - cco.ASSUMPTIONS["fco_cylinder_mpa"] / vsv.value("karthik2011.eps_co_fc_divisor"), "DIFFERS_DOCUMENTED")
    out["saatcioglu1992.peak_strain_factor"] = ("mander_confinement.confined_peak_strain factor (same form, eqs. 12-13 of L075)",
                                                (mc.confined_peak_strain(1.0, 1.0, 2.0) - 1.0) / 1.0)
    out["karthik2011.eps_cc_factor"] = ("mander_confinement.confined_peak_strain factor", (mc.confined_peak_strain(1.0, 1.0, 2.0) - 1.0) / 1.0)
    out["karthik2011.ft_coeff"] = ("concrete_grade wall ft override 0.3 fck^(2/3) at M30 divided by sqrt(f'c) (a different tension-strength rule)",
                                   __import__("components.sections.concrete_grade", fromlist=["x"]).grade_properties("M30")["fctm_mpa"]
                                   / math.sqrt(__import__("components.sections.concrete_grade", fromlist=["x"]).grade_properties("M30")["fc_cylinder_mpa"]),
                                   "DIFFERS_DOCUMENTED")
    out["mander1988.peak_strain_factor"] = ("mander_confinement.confined_peak_strain factor", (mc.confined_peak_strain(1.0, 1.0, 2.0) - 1.0))
    # L071 / L072 (read in full 2026-12-05): hoop strain and eps_cu coefficient already held by column_confinement_option
    out["niroomandi2016.eps_su_uls"] = ("column_confinement_option.ASSUMPTIONS hoop_ultimate_strain (default)", cco.ASSUMPTIONS["hoop_ultimate_strain"])
    out["bosco2008.hoop.eps_shu"] = ("column_confinement_option.ASSUMPTIONS hoop_ultimate_strain_sensitivity (high case)", max(cco.ASSUMPTIONS["hoop_ultimate_strain_sensitivity"]))
    for _k14 in ("niroomandi2016.ecu.coeff", "bosco2008.ecu.coeff"):
        out[_k14] = ("column_confinement_option.ASSUMPTIONS ecu_coefficients (k = 1.4 option)", max(cco.ASSUMPTIONS["ecu_coefficients"]))
    for source, consumer in (("niroomandi2016", "niroomandi2016_wall_fe.ultimate_strain"),
                             ("bosco2008", "bosco2008_rc_member_stiffness.confined_ultimate_strain")):
        out[f"{source}.ecu.base"] = (
            f"{consumer} reads the source value; cross-check against the shared closed-form default (rho_s -> 0)",
            mc.ultimate_strain_energy_balance(1e-300, 1.0, 1.0, 1.0, coefficient=1.0),
        )
    out["bosco2008.Lsp.coeff"] = ("shegay2019.nz.Lp.sp_coeff used by wall_deformation_capacity.nz_lsp (same printed 0.022)", vsv.value("shegay2019.nz.Lp.sp_coeff"))
    out["niroomandi2016.Ec_coeff"] = ("REGISTER CROSS-CHECK ONLY, no code consumer: mander1988.Ec_coeff (same printed 5000 sqrt(f'c)); production concrete_grade uses the IS 456 5000 sqrt(fck) on cube strength, a different formula", vsv.value("mander1988.Ec_coeff"))
    # Kolozvari et al. (2018) RW-A15-P10-S78 (Table 2) against the wall reference profile that the cards were built from
    from components.sections import definitions as _defs
    _wp = _defs.WALL_REFERENCE_PROFILE
    _g = _wp["specimen_geometry_in"]
    for key, inch in (("t", _g["thickness"]), ("L", _g["length"]), ("H", _g["height"])):
        out[f"kolozvari2018.RW_A15_P10_S78.{key}"] = (f"definitions.WALL_REFERENCE_PROFILE specimen_geometry_in.{ {'t': 'thickness', 'L': 'length', 'H': 'height'}[key]} x 0.0254 (profile in inches; paper prints rounded SI)",
                                                      inch * 0.0254, "DIFFERS_DOCUMENTED" if abs(inch * 0.0254 - vsv.value(f"kolozvari2018.RW_A15_P10_S78.{key}")) > 1e-9 else None)
    out["kolozvari2018.RW_A15_P10_S78.fc"] = ("WALL_REFERENCE_PROFILE concrete_unconfined.fc_ksi x 6.894757 (rounded in the paper)", _wp["concrete_unconfined"]["fc_ksi"] * 6.894757,
                                              "DIFFERS_DOCUMENTED")
    # task 10 (2026-12-06): IS 456 (L069) and the eurocodeapplied.com EC2 table (L079) against the repo's concrete_grade and other registered copies
    from components.sections import concrete_grade as _cg
    _m30 = _cg.grade_properties("M30")
    # is456_2000.cl6_2_3_1.Ec_coeff and the seven-class ec2_applied fck/fck_cube/fctm cells are read by concrete_grade itself since the
    # 2026-12-06 merge (BY_CONSTRUCTION below); comparing them with concrete_grade here would be register-to-register.
    out["is456_2000.cl6_2_2.fcr_coeff"] = ("concrete_grade wall ft 0.3 (0.8 fck)^(2/3) / sqrt(fck) at M30 (direct tension on an ASSUMED cylinder, not the IS 456 flexural strength)",
                                           _m30["fctm_mpa"] / math.sqrt(30.0), "DIFFERS_DOCUMENTED")
    out["is456_2000.cl38_1.eps_c0"] = ("concrete_grade.EPS_C0 magnitude", -_cg.EPS_C0)
    out["ec2_applied.fcm_offset"] = ("en2023.fcm_offset (L068, same in both editions)", vsv.value("en2023.fcm_offset"))
    out["ec2_applied.fctm_coeff_le_C50"] = ("en2023.fctm_coeff_le_C50 (L068)", vsv.value("en2023.fctm_coeff_le_C50"))
    out["ec2_applied.fctm_ln_coeff_gt_C50"] = ("fib2010.fctm.coeff_gt_C50 (L066, same 2.12 ln form)", vsv.value("fib2010.fctm.coeff_gt_C50"))
    return out


_RT = ROOT / "LITERATURE" / "Components" / "REGISTER_RUNTIME_CONSUMERS.json"
_RUNTIME = json.loads(_RT.read_text(encoding="utf-8")) if _RT.exists() else {}


def rows() -> list:
    cons = consumers()
    sources = source_index()
    locators = checked_locators()
    out = []
    for k in vsv.keys():
        v = vsv.get(k)
        # Keep independent catalog comparisons and actual solver wiring visible together.
        peer_consumer = next((module.removesuffix('.py') for module in _RUNTIME.get(k, ())
                              if module.endswith(('material_source_sets.py', 'wall_boundary_mapping.py'))), None)
        if k in cons:
            desc, cv, *flag = cons[k]
            flag = [f for f in flag if f]
            ok = math.isclose(cv, v.value, rel_tol=1e-5 if k.endswith("ft_coeff") else 1e-9, abs_tol=1e-12)  # ft_coeff: card ft was converted from ksi
            check, cvs = ("MATCH" if ok else (flag[0] if flag else "MISMATCH")), f"{cv:.10g}"
            if k.startswith("peer_b3.") and peer_consumer:
                desc += f" (catalog check); {peer_consumer} reads the register for the PEER research profile"
        elif k in ("mander1988.fcc_c1", "mander1988.fcc_c2", "mander1988.fcc_c3"):
            desc, cvs, check = "mander_confinement.confined_peak_strength literal (equality enforced by tests/test_verified_source_values.py)", "", "BY_CONSTRUCTION"
        elif k in ("scott1982.residual_over_Kfc", "saatcioglu1992.residual_over_fcc"):
            desc, cvs, check = "column_confinement_option.literature_core_values core_fpcu = residual x f'cc (reads verified_source_values)", "", "BY_CONSTRUCTION"
        elif k.startswith(("uriz2008.", "karamanci2014.")):
            desc, cvs, check = "components/sections/steel_brace_models.py (reads verified_source_values; selectable brace option, NOT applied to the building model, which still uses corotTruss Steel01)", "", "BY_CONSTRUCTION"
        elif k.startswith("en2023."):
            desc, cvs, check = "components/sections/concrete_grade.py en1992_2023_* (calls verified_source_values)", "", "BY_CONSTRUCTION"
        elif k == "is456_2000.cl6_2_3_1.Ec_coeff":
            desc, cvs, check = "components/sections/concrete_grade.py grade_properties (reads verified_source_values; existing numerical formula unchanged)", "", "BY_CONSTRUCTION"
        elif k.startswith("ec2_applied.") and k.split(".")[1] in (
                "C20_25", "C25_30", "C30_37", "C35_45", "C40_50", "C45_55", "C50_60") and k.rsplit(".", 1)[1] in ("fck", "fck_cube", "fctm"):
            desc, cvs, check = "components/sections/concrete_grade.py EN1992_CLASSES (reads verified_source_values; existing comparison table unchanged)", "", "BY_CONSTRUCTION"
        elif k in _RUNTIME:
            mods = [m for m in _RUNTIME[k] if not m.endswith("literature_parameter_sets.py")]
            desc, cvs, check = ((", ".join(mods) + " (read at run time; see REGISTER_RUNTIME_CONSUMERS.json)") if mods else
                                "components/sections/literature_parameter_sets.py typed accessor (benchmark and opt-in data; NOT applied to the building model)"), "", "RUNTIME_CONSUMED"
        else:
            desc, cvs, check = "none (available through verified_source_values; not applied to the building model)", "", "NOT_APPLIED_TO_MODEL"
        if v.source not in sources:
            raise ValueError(f"Missing master-index source {v.source} for {k}")
        out.append(dict(Key=k, Value=str(v.value), Unit=v.unit, Printed=f"{v.printed_value:g} {v.printed_unit}", Source=v.source, Locator=v.locator,
                        Meaning=v.meaning, Register_rows=v.rows, Consumer=desc, Consumer_value=cvs, Check=check,
                        **citation_fields(v, sources[v.source], locators.get(k, {}))))
    return out


def render():
    rs = rows()
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    # Count every emitted status once, including runtime-observed access.
    n = dict.fromkeys(("MATCH", "MISMATCH", "DIFFERS_DOCUMENTED", "BY_CONSTRUCTION",
                       "NOT_APPLIED_TO_MODEL", "RUNTIME_CONSUMED"), 0)
    for row in rs:
        n[row["Check"]] = n.get(row["Check"], 0) + 1
    md = ["# Text-verified source values and where the code uses them", "",
          "Generated by `tools/build_verified_values_register.py` from `components/sections/verified_source_values.py`; do not edit by hand. "
          "Any module gets a value with `from components.sections import verified_source_values as vsv; vsv.value('carreno.cR1')` "
          "(units: MPa, kN/m, dimensionless; `vsv.value(key, 'kN/m2')` converts).", "",
          f"Rows: {len(rs)}; " + ", ".join(f"{c} {v}" for c, v in n.items()) + ". Sources resolve in [`../MASTER_LITERATURE_INDEX.csv`](../MASTER_LITERATURE_INDEX.csv). "
          "A value being text-verified means it was read in the source, not that it describes the thesis building. "
          "RUNTIME_CONSUMED records a read observed during tests. It includes opt-in reference and benchmark code, "
          "so the label alone does not establish a solver material assignment.", "",
          "The CSV includes title, authors, publication, date, DOI, source URL, printed number and unit, explicit page fields, "
          "value basis and observed runtime modules. The full Locator retains section, equation, figure and table references. "
          "Where available, the rechecked locator gives the exact page and source unit verified against the cited copy. "
          "An empty page field means that the register did not record a page of that kind. PDF page numbers depend on the copy. "
          "See the [value verification guide](../THESIS_VALUE_VERIFICATION.md) for worked calculations.", "",
          "| Key | Value | Unit | Printed | Source | Locator | Consumer | Check |", "|---|---|---|---|---|---|---|---|"]
    for r in rs:
        source = f"[{r['Source']}](<{r['Source_URL']}>)" if r['Source_URL'] else r['Source']
        locator = r['Locator']
        if r['Rechecked_locator']:
            locator += f" Rechecked: {r['Rechecked_locator']} Printed p. {r['Cited_pages']}; PDF p. {r['PDF_pages']}."
        md.append(f"| `{r['Key']}` | {r['Value']} | {r['Unit']} | {r['Printed']} | {source} | {locator} | {r['Consumer']} | {r['Check']} |")
    return buf.getvalue(), "\n".join(md) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    c, m = render()
    if a.check:
        ok = OUT_CSV.exists() and OUT_CSV.read_text(encoding="utf-8") == c and OUT_MD.read_text(encoding="utf-8") == m
        print("UP_TO_DATE" if ok else "STALE")
        return 0 if ok else 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_CSV.write_text(c, encoding="utf-8")
    OUT_MD.write_text(m, encoding="utf-8")
    print(f"rows={len(c.splitlines()) - 1}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
