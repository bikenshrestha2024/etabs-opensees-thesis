"""Side-by-side column core inputs for the two NLTHA confinement cases.

[REF Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804);
NBC 105:2025 Cl. 9.3.1.1 and Annex A Cl. 4.3, printed pp. 45, 67–70]

Writes docs/validation/20261202_COLUMN_CONFINEMENT_CASE_PAIR.{md,json}. The table
lists INPUTS only. Analysis results for the two cases need the Windows OpenSeesPy
run; nothing here is a result or an acceptance.

Usage: python tools/build_column_confinement_case_pair.py [--out-dir docs/validation]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections.column_confinement_option import (  # noqa: E402
    ASSUMPTIONS, ENV_ECU_COEFFICIENT, ENV_MODE, MODE_LITERATURE, MODE_UNCONFINED, STATUS_LABEL,
    is_column_key, literature_core_values)
from components.sections.definitions import RC_SECTION_CONFIG  # noqa: E402


def _bases() -> dict:
    cover = json.loads((ROOT / "Material_Catalog" / "Official_Concrete01.json").read_text(encoding="utf-8"))["parameters"]
    return {"PUBLISHED_REFERENCE": abs(float(cover["fpc_MPa"])), "M30_FE500_SENSITIVITY": 24.0}


def build() -> dict:
    cases = {}
    for basis, fco in _bases().items():
        rows = {}
        for key, cfg in RC_SECTION_CONFIG.items():
            if not is_column_key(key):
                continue
            unconfined = {"core_fcc_mpa": fco, "core_epsc0": -0.002, "core_fpcu_mpa": 0.0, "core_epsU": -0.006}
            conf = {}
            for coef in (0.6, 1.4):
                v = literature_core_values(cfg, fco_mpa=fco, fyh_mpa=500.0, ecu_coefficient=coef)
                conf[str(coef)] = {k: v[k] for k in ("core_fcc_mpa", "core_epsc0", "core_fpcu_mpa", "core_epsU")}
                conf[str(coef)]["fcc_over_fco"] = v["mander"]["fcc_over_fco"]
            rows[key] = {"fco_mpa": fco, "UNCONFINED": unconfined, MODE_LITERATURE: conf}
        cases[basis] = rows
    return {"status": STATUS_LABEL, "scope": "Columns only; inputs, not results",
            "switches": {"mode": ENV_MODE, "ecu_coefficient": ENV_ECU_COEFFICIENT},
            "assumptions": ASSUMPTIONS, "cases": cases}


def _markdown(data: dict) -> str:
    out = ["# Column core confinement: case pair (inputs), 2026-12-02", "",
           f"**Status:** `{data['status']}` for the confined case. Inputs only; the thesis results for the two cases come from the Windows OpenSeesPy run. "
           "Nothing here is a calibration, a validation or a code-acceptance result.", "",
           "**Cases.** `UNCONFINED` is the default and the lower-bound sensitivity. `LITERATURE_CODE_MINIMUM` is the confined case, "
           "justified by NBC 105:2025 Cl. 9.3.1.1 and Annex A Cl. 4.3 only if the real columns meet Cl. 4.3. "
           "The f'cc, eps_cc and eps_cu relations are Mander et al. (1988), not NBC 105.", "",
           "**Run both.**", "",
           f"- Unconfined: leave `{data['switches']['mode']}` unset, or set it to `UNCONFINED`.",
           f"- Confined: set `{data['switches']['mode']}=LITERATURE_CODE_MINIMUM` (environment) or `column_core_confinement` in the exploratory config; "
           f"set `{data['switches']['ecu_coefficient']}` (or `column_confinement_ecu_coefficient`) to `0.6` (default, conservative) or `1.4`.",
           "- Report both sets of results side by side, and state the detailing assumptions below.", ""]
    for basis, rows in data["cases"].items():
        out += [f"## Concrete basis `{basis}`", "",
                "| Section | f'co (MPa) | Case | f'cc (MPa) | f'cc/f'co | eps_c0 | f'pcu (MPa) | eps_U |", "|---|---|---|---|---|---|---|---|"]
        for key, r in rows.items():
            u = r["UNCONFINED"]
            out.append(f"| {key} | {r['fco_mpa']:.2f} | UNCONFINED | {u['core_fcc_mpa']:.2f} | 1.000 | {u['core_epsc0']:.5f} | {u['core_fpcu_mpa']:.2f} | {u['core_epsU']:.5f} |")
            for coef, c in r[MODE_LITERATURE].items():
                out.append(f"| {key} | {r['fco_mpa']:.2f} | CONFINED, eps_cu coef {coef} | {c['core_fcc_mpa']:.2f} | {c['fcc_over_fco']:.3f} | {c['core_epsc0']:.5f} | {c['core_fpcu_mpa']:.2f} | {c['core_epsU']:.5f} |")
        out.append("")
    out += ["## Assumptions behind the confined case", ""]
    out += [f"- **{k}:** {v}" for k, v in data["assumptions"].items()]
    out += ["", "## Limits", "",
            "- The real column reinforcement is not in the repository. Both templates fail the Annex A Cl. 4.2.2 longitudinal-ratio minimum (see `20261201_LITERATURE_CONFINEMENT_REGISTER.md`).",
            "- Cover, beams, beam-column joints and walls are unchanged; wall web stays unconfined.",
            "- If the approved reinforcement register (`APPROVED_FROM_ETABS_DRAWINGS`) is supplied later, rebuild the confined case from it instead of the code-minimum assumption."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "validation"))
    args = ap.parse_args()
    data = build()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "20261202_COLUMN_CONFINEMENT_CASE_PAIR.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "20261202_COLUMN_CONFINEMENT_CASE_PAIR.md").write_text(_markdown(data), encoding="utf-8")
    print(json.dumps({"bases": list(data["cases"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
