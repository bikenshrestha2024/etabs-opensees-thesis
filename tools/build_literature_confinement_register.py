"""Build the literature/code-minimum confinement register for the RC column templates.

[REF NBC105-2025 Annex A §§4.2-4.3, printed pp.65-69; Mander, Priestley & Park (1988),
DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804)]

Input: the repository's EXISTING column bar-layout templates
(components.sections.definitions.RC_SECTION_CONFIG; width, depth, cover, tie and bar
diameter, bars per side). Everything else is an explicit literature/code assumption
recorded in the output. No ETABS drawing or measured reinforcement is used, so the
status is CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED.

Usage: python tools/build_literature_confinement_register.py [--out-dir docs/validation]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nbc105.annex_a_rc_detailing import rc_column_confinement_requirement  # noqa: E402
from components.sections.definitions import RC_SECTION_CONFIG  # noqa: E402
from components.sections.mander_confinement import column_confinement_from_detailing  # noqa: E402

ASSUMPTIONS = {
    "fck_cube_mpa": 30.0,
    "fco_cylinder_mpa": 24.0,
    "fco_basis": "repo research baseline: M30 cube label x 0.8 (ASSUMED conversion, Material_Catalog/M30_Fe500_Concrete01.json)",
    "fyh_mpa": 500.0,
    "fyh_basis": "Fe500 nominal (repo research baseline)",
    "eps_co": 0.002,
    "hoop_ultimate_strain": 0.10,
    "hoop_ultimate_strain_basis": "ASSUMED typical reinforcing-steel ultimate strain; not a measured or code-printed value; vary it in sensitivity",
    "ecu_coefficients": [1.4, 0.6],
    "ecu_coefficient_basis": "commonly quoted energy-balance estimate (1.4) and conservative lower bound (0.6); the adopted one is a project decision",
    "storey_height_m": 3.8,
    "clear_length_mm": 3000.0,
    "clear_length_basis": "95 m / 25 storeys = 3.8 m less an assumed 0.8 m beam depth; lo = max(Dc, lcl/6, 450) is insensitive to this here",
    "cover_basis": "template cover_mm taken as CLEAR cover to the outer face of the hoop (ASSUMED)",
    "bar_engagement": "every longitudinal bar assumed engaged by a hoop leg or cross-tie",
    "hoop_spacing": "NBC Annex A 4.3(b) special-confinement limit min(Bc/4, 8 db, 100 mm)",
    "legs": "smallest leg count per direction with leg spacing <= 300 mm (Annex A 4.2.3(d))",
}


def _column_row(key: str, cfg: dict) -> dict:
    b, d = float(cfg["width_mm"]), float(cfg["depth_mm"])
    cover, dh, db = float(cfg["cover_mm"]), float(cfg["tie_diameter_mm"]), float(cfg["bar_diameter_mm"])
    bps = int(cfg["bars_per_side"])
    n_bars = 4 * (bps - 1)
    spacing = min(min(b, d) / 4.0, 8.0 * db, 100.0)
    core_cl_x = b - 2.0 * cover - dh
    core_cl_y = d - 2.0 * cover - dh
    legs_x = math.ceil(core_cl_x / 300.0) + 1
    legs_y = math.ceil(core_cl_y / 300.0) + 1
    leg_spacing = max(core_cl_x / (legs_x - 1), core_cl_y / (legs_y - 1))
    annex = rc_column_confinement_requirement(
        width_mm=b, depth_mm=d, clear_length_mm=ASSUMPTIONS["clear_length_mm"], cover_mm=cover,
        longitudinal_bar_diameter_mm=db, longitudinal_bar_count=n_bars,
        hoop_diameter_mm=dh, hoop_spacing_mm=spacing, leg_spacing_mm=leg_spacing,
        fck_mpa=ASSUMPTIONS["fck_cube_mpa"], fy_hoop_mpa=ASSUMPTIONS["fyh_mpa"])
    mander = column_confinement_from_detailing(
        width_mm=b, depth_mm=d, cover_mm=cover, hoop_diameter_mm=dh, hoop_spacing_mm=spacing,
        longitudinal_bar_diameter_mm=db, bars_per_side=bps, legs_x=legs_x, legs_y=legs_y,
        fco_mpa=ASSUMPTIONS["fco_cylinder_mpa"], fyh_mpa=ASSUMPTIONS["fyh_mpa"],
        eps_co=ASSUMPTIONS["eps_co"], hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"],
        ecu_coefficients=ASSUMPTIONS["ecu_coefficients"])
    fcc = mander["fcc_mpa"]
    return {
        "section_key": key,
        "template": {"width_mm": b, "depth_mm": d, "cover_mm": cover, "tie_diameter_mm": dh,
                     "bar_diameter_mm": db, "bars_per_side": bps, "bar_count": n_bars,
                     "template_core_fcc_mpa": cfg.get("core_fcc_mpa"),
                     "template_core_epsc0": cfg.get("core_epsc0"),
                     "template_core_epsU": cfg.get("core_epsU")},
        "adopted_detailing": {"hoop_spacing_mm": spacing, "legs_x": legs_x, "legs_y": legs_y,
                              "max_leg_spacing_mm": round(leg_spacing, 3)},
        "annex_a_checks": annex,
        "mander": mander,
        "candidate_frame_core_overrides": {
            "frame.core_fcc_mpa": round(fcc, 4),
            "frame.core_epsc0": -round(mander["eps_cc"], 6),
            "frame.core_fpcu_mpa": round(0.2 * fcc, 4),
            "frame.core_epsU": -round(mander["eps_cu_by_coefficient"]["0.6"], 6),
            "note": "fpcu = 0.2 f'cc follows the repo's residual convention; epsU uses the conservative 0.6 coefficient; global overrides cannot differ per section, so use the controlling (lowest) column as a sensitivity",
        },
    }


def build() -> dict:
    rows = [_column_row(k, v) for k, v in RC_SECTION_CONFIG.items() if k.startswith("RC_COLUMN")]
    return {"status": "CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED",
            "scope": "Columns only; beams, joints and walls not covered",
            "assumptions": ASSUMPTIONS, "columns": rows}


def _markdown(data: dict) -> str:
    out = ["# Literature / code-minimum confinement register for the RC column templates, 2026-12-01", "",
           f"**Status:** `{data['status']}`. Generated by `tools/build_literature_confinement_register.py`; "
           "no ETABS drawing and no measured reinforcement were used. It is a candidate input for sensitivity runs, "
           "not a calibration and not a design check.", "",
           "**Source rules:** NBC 105:2025 Annex A §4.2.2/§4.2.3/§4.3 (printed pp. 65-69; equations 4.3.1 and 4.3.3 read from the page image) "
           "for hoop spacing and Ash; Mander, Priestley and Park (1988) for confined strength and strain.", "",
           "## Assumptions (all explicit)", ""]
    out += [f"- **{k}:** {v}" for k, v in data["assumptions"].items()]
    for r in data["columns"]:
        t, a, an, m, c = r["template"], r["adopted_detailing"], r["annex_a_checks"], r["mander"], r["candidate_frame_core_overrides"]
        out += ["", f"## {r['section_key']}", "",
                f"Template: {t['width_mm']:.0f} x {t['depth_mm']:.0f} mm, cover {t['cover_mm']:.0f}, hoop {t['tie_diameter_mm']:.0f} mm, "
                f"{t['bar_count']} x {t['bar_diameter_mm']:.0f} mm bars ({t['bars_per_side']} per side).", "",
                "| Item | Value |", "|---|---|",
                f"| Adopted hoop spacing (Annex A 4.3 b) | {a['hoop_spacing_mm']:.0f} mm |",
                f"| Legs per direction / max leg spacing | {a['legs_x']} / {a['max_leg_spacing_mm']:.1f} mm |",
                f"| Special-confinement length lo (4.3.1) | {an['lo_mm']:.0f} mm |",
                f"| Ash required (4.3.3, h = 300) / provided | {an['ash_required_mm2']:.1f} / {an['ash_provided_mm2']:.1f} mm2 |",
                f"| Longitudinal ratio (limit 0.01-0.04) | {an['longitudinal_ratio']:.4f} |",
                f"| All printed Annex A minima pass | **{an['all_printed_minima_pass']}** |",
                f"| ke | {m['ke']:.4f} |",
                f"| Effective lateral pressure | {m['effective_lateral_pressure_mpa']:.3f} MPa |",
                f"| f'cc (f'co = {data['assumptions']['fco_cylinder_mpa']:.0f} MPa) | {m['fcc_mpa']:.2f} MPa (ratio {m['fcc_over_fco']:.3f}) |",
                f"| eps_cc | {m['eps_cc']:.5f} |",
                f"| eps_cu, coefficient 1.4 / 0.6 | {m['eps_cu_by_coefficient']['1.4']:.5f} / {m['eps_cu_by_coefficient']['0.6']:.5f} |",
                f"| Template core f'cc / eps_c0 / eps_U (existing, undocumented origin) | {t['template_core_fcc_mpa']} / {t['template_core_epsc0']} / {t['template_core_epsU']} |", "",
                "Failed Annex A checks: " + (", ".join(k for k, v in an["checks"].items() if not v) or "none"), "",
                "Candidate overrides (for sensitivity only): `" + json.dumps({k: v for k, v in c.items() if k != 'note'}) + "`"]
    out += ["", "## Findings", "",
            "1. The bar-layout templates have a longitudinal ratio below the Annex A §4.2.2 minimum of 0.01. The templates are not code-conforming as drawn; the real ETABS reinforcement may differ.",
            "2. With Annex A minimum hoops and cross-ties the Mander peak strength ratio is higher than the template's 1.26 (44.1/35); the template's confined values have no recorded origin.",
            "3. The research building path currently uses UNCONFINED cover and core values; applying the candidate overrides is a physics change to be decided by the user.",
            "4. Beams, beam-column joints and walls are not covered here."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "validation"))
    args = ap.parse_args()
    data = build()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "20261201_LITERATURE_CONFINEMENT_REGISTER.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "20261201_LITERATURE_CONFINEMENT_REGISTER.md").write_text(_markdown(data), encoding="utf-8")
    print(json.dumps({"status": data["status"], "columns": [r["section_key"] for r in data["columns"]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
