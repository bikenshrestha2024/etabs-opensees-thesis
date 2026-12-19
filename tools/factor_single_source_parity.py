"""Line-by-line evidence that every NBC factor copy equals its single source.

[REF engineering/registry/CODE_VALUE_LOCATORS.csv; components/nbc105/constants.py;
 NBC 105:2025 §3.4 Table 3-1 and §3.6.1 Eq. 3.6(1) (printed p. 19), §3.6 lambda,
 S multipliers and §3.6.2 (printed p. 20),
 §5.2 Table 5-1 (printed p. 30); IS 16700:2023 §7.2(d) (printed p. 7)]

For each derived copy (module, attribute, key) the table gives the value read at
import time, the constant it must equal, the locator ID of the printed value, the
printed and PDF page, and PASS or FAIL. Read-only; it changes no model and is not
engineering acceptance.

    python tools/factor_single_source_parity.py --out docs/validation/<folder>
"""
from __future__ import annotations

import argparse
import csv
import importlib
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

LOCATORS = "engineering/registry/CODE_VALUE_LOCATORS.csv"
C = "components.nbc105.constants"
T51 = "NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS"
LAM = "NBC105_3_6_LAMBDA"
ORTHO = "NBC105_3_6_2_ORTHOGONAL_FRACTION"
T31 = "NBC105_TABLE_3_1_FLEXURAL"
COMB = "NBC105_3_6_1_COMBINATIONS"
SMULT = "NBC105_3_6_1_S_MULTIPLIERS"
IS = ("components.model.analysis_basis", "IS16700_INITIAL_PDELTA_FACTORS")
_T51_IDS = {"dead": "NBC-5.2-DEAD", "storage_live": "NBC-5.2-T5.1-STORAGE",
            "other_live": "NBC-5.2-T5.1-OTHER", "roof_live": "NBC-5.2-T5.1-ROOF"}
_LAM_IDS = {"storage": "NBC-3.6-LAMBDA-STORAGE", "other": "NBC-3.6-LAMBDA-OTHER"}
_T31_IDS = {"beam": "BEAM", "column": "COLUMNS", "wall_cracked": "WALL-CRACKED",
            "wall_uncracked": "WALL-UNCRACKED", "masonry_wall": "MASONRY-WALL", "flat_slab": "FLAT-SLAB"}
_ESM = ("components.equivalent_static.code_basis", "components.equivalent_static.legacy_code_basis")


def _copies() -> list[tuple]:
    """(module, path to the value, source constant, key in the constant or index, locator ID)."""
    rows = []
    for k, vid in _T51_IDS.items():
        rows += [(C, (T51, k), (C, T51, k), vid),
                 ("components.model.load_case_purpose", ("SEISMIC_FACTORS", k.upper()), (C, T51, k), vid),
                 ("components.model.load_accounting", ("SEISMIC_MASS_FACTOR", k), (C, T51, k), vid)]
        for mod in _ESM:
            rows += [(mod, ("NBC105_ESM_TABLE5_1_FACTORS", k), (C, T51, k), vid),
                     (mod, ("EARTHQUAKE_MASS_SOURCE", f"{k.replace('_live', '')}_live_factor"
                            if k != "dead" else "dead_load_factor"), (C, T51, k), vid)]
    for k in ("storage_live", "other_live", "roof_live"):
        rows.append(("components.nbc105.clause_05_dynamic_characteristics",
                     ("LIVE_LOAD_FACTORS", k.replace("_live", "")), (C, T51, k), _T51_IDS[k]))
    for k, vid in _LAM_IDS.items():
        rows += [(C, (LAM, k), (C, LAM, k), vid),
                 ("components.model.load_accounting", ("LIVE_LOAD_COMBINATION_FACTOR", k), (C, LAM, k), vid),
                 ("components.nbc105.clause_03_scope_of_analysis", ("LIVE_COMBINATION_FACTORS", k), (C, LAM, k), vid)]
        for mod in _ESM:
            rows += [(mod, ("LIVE_LOAD_FACTORS", "storage_facilities" if k == "storage" else "other_occupancy"),
                      (C, LAM, k), vid),
                     (mod, ("NBC105_LOAD_FACTORS", f"lambda_{k}"), (C, LAM, k), vid)]
    rows.append((C, (ORTHO,), (C, ORTHO, None), "NBC-3.6.2-ORTHO-FRACTION"))
    for mod in _ESM:
        rows.append((mod, ("NBC105_LOAD_FACTORS", "nonparallel_orthogonal_factor"), (C, ORTHO, None),
                     "NBC-3.6.2-ORTHO-FRACTION"))
    c3_keys = {"wall_cracked": "cracked wall", "wall_uncracked": "uncracked wall",
               "masonry_wall": "masonry wall", "flat_slab": "flat slab"}
    for k, tag in _T31_IDS.items():
        for i, (state, ab, esm) in enumerate((("ULT", "ULS", "ultimate"), ("SERV", "SLS", "serviceability"))):
            vid = f"NBC-T3.1-{tag}-{state}"
            rows += [(C, (T31, k, i), (C, T31, (k, i)), vid),
                     ("components.model.analysis_basis", ("NBC105_FLEXURAL_MODIFIERS", k, ab), (C, T31, (k, i)), vid),
                     ("components.nbc105.clause_03_scope_of_analysis", ("CRACKED_FLEXURAL_FACTORS", c3_keys.get(k, k), i),
                      (C, T31, (k, i)), vid)]
            rows += [(mod, ("CRACKED_STIFFNESS_MODIFIERS", k, esm), (C, T31, (k, i)), vid) for mod in _ESM]
    la = "components.model.load_accounting"
    combo = {("gravity", "DL"): ("C1-DL", [(la, "gravity_strength")], "strength_gravity"),
             ("gravity", "LL"): ("C1-LL", [(la, "gravity_strength")], "strength_gravity"),
             ("gravity_with_S", "DL"): ("C2-DL", [(la, "gravity_plus_snow_liquid_earth")], "strength_with_S"),
             ("gravity_with_S", "LL"): ("C2-LL", [(la, "gravity_plus_snow_liquid_earth")], "strength_with_S"),
             ("gravity_with_S", "S"): ("C2-S", [(la, "gravity_plus_snow_liquid_earth")], None),
             ("seismic", "DL"): ("C3-DL", [(la, "seismic_plus"), (la, "seismic_minus")], "seismic"),
             ("seismic", "E"): ("C3-E", [(la, "seismic_plus")], "seismic"),
             ("overturning", "DL"): ("C4-DL", [(la, "seismic_overturning_plus"), (la, "seismic_overturning_minus")],
                                     "seismic_overturning"),
             ("overturning", "E"): ("C4-E", [(la, "seismic_overturning_plus")], "seismic_overturning")}
    for (group, key), (suffix, la_rows, esm_key) in combo.items():
        src, vid = (C, COMB, (group, key)), f"NBC-3.6.1-{suffix}"
        rows.append((C, (COMB, group, key), src, vid))
        rows += [(mod, ("NBC105_COMBINATIONS", name, key), src, vid) for mod, name in la_rows]
        if esm_key:
            rows += [(mod, ("NBC105_LOAD_FACTORS", esm_key, key), src, vid) for mod in _ESM]
    for key, tag in (("snow", "SNOW"), ("static_liquid", "LIQUID"), ("earth_pressure", "EARTH")):
        rows.append((C, (SMULT, key), (C, SMULT, key), f"NBC-3.6.1-S-{tag}"))
    for mod in _ESM:
        rows += [(mod, ("NBC105_LOAD_FACTORS", "S_snow_or_static_liquid"), (C, SMULT, "snow"), "NBC-3.6.1-S-SNOW"),
                 (mod, ("NBC105_LOAD_FACTORS", "S_earth_pressure"), (C, SMULT, "earth_pressure"), "NBC-3.6.1-S-EARTH")]
    for key, vid in (("DL", "IS-7.2d-DL"), ("IL", "IS-7.2d-IL"), ("EL_or_WL", "IS-7.2d-EL")):
        rows.append((IS[0], (IS[1], key), (IS[0], IS[1], key), vid))
    ec, et = "components.validation.eq_pdelta_case_contract", "components.model.eq_pdelta_initial_tangent"
    for pattern in ("Self Weight", "Floor Finish", "Partition", "Wall"):
        rows += [(ec, ("INITIAL_POSITIVE", pattern), (IS[0], IS[1], "DL"), "IS-7.2d-DL"),
                 (et, ("IS_INITIAL", pattern), (IS[0], IS[1], "DL"), "IS-7.2d-DL")]
    rows += [(ec, ("INITIAL_POSITIVE", "Live"), (IS[0], IS[1], "IL"), "IS-7.2d-IL"),
             (et, ("IS_INITIAL", "Live"), (IS[0], IS[1], "IL"), "IS-7.2d-IL"),
             (ec, ("POSITIVE_EARTHQUAKE",), (IS[0], IS[1], "EL_or_WL"), "IS-7.2d-EL"),
             (et, ("_EL",), (IS[0], IS[1], "EL_or_WL"), "IS-7.2d-EL")]
    return rows


def _dig(obj, path):
    for step in path:
        obj = obj[step]
    return obj


def parity_rows(root: Path = _REPO) -> list[dict]:
    with open(Path(root) / LOCATORS, newline="", encoding="utf-8") as fh:
        loc = {r["value_id"]: r for r in csv.DictReader(fh)}
    out = []
    for module, path, (smod, sname, skey), vid in _copies():
        value = _dig(getattr(importlib.import_module(module), path[0]), path[1:])
        source = getattr(importlib.import_module(smod), sname)
        if skey is not None:
            source = _dig(source, skey if isinstance(skey, tuple) else (skey,))
        printed = float(loc[vid]["encoded_value"])
        ok = value == source == printed
        out.append({"module": module, "attribute": ".".join(str(p) for p in path), "value": value,
                    "single_source": f"{smod}.{sname}" + (f"[{skey}]" if skey is not None else ""),
                    "source_value": source, "locator_id": vid, "printed_value": printed,
                    "code": loc[vid]["code"], "clause": loc[vid]["clause"],
                    "table_or_figure": loc[vid]["table_or_figure"], "printed_page": loc[vid]["printed_page"],
                    "pdf_page": loc[vid]["pdf_page"], "status": "PASS" if ok else "FAIL"})
    return out


def write_outputs(rows: list[dict], out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written = [out / "FACTOR_SINGLE_SOURCE_PARITY.csv"]
    with open(written[0], "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    by_const = {}
    for r in rows:
        key = r["single_source"].split("[")[0].rsplit(".", 1)[1]
        by_const.setdefault(key, [0, 0])[0 if r["status"] == "PASS" else 1] += 1
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        names = sorted(by_const)
        fig, ax = plt.subplots(figsize=(9, 3.6))
        ax.barh(names, [by_const[n][0] for n in names], color="#2e7d32", label="PASS")
        ax.barh(names, [by_const[n][1] for n in names], left=[by_const[n][0] for n in names],
                color="#c62828", label="FAIL")
        ax.set_xlabel("values checked (copy = constant = printed page)")
        ax.set_title("Each NBC/IS factor copy against its single source")
        ax.legend(loc="lower right")
        fig.tight_layout()
        written.append(out / "charts" / "05_single_source_parity.png")
        written[-1].parent.mkdir(exist_ok=True)
        fig.savefig(written[-1], dpi=150)
        plt.close(fig)
    except ImportError:
        pass
    try:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Parity"
        ws.append(list(rows[0]))
        for r in rows:
            ws.append([str(v) if isinstance(v, tuple) else v for v in r.values()])
        ws.auto_filter.ref = ws.dimensions
        ws.freeze_panes = "A2"
        written.append(out / "FACTOR_SINGLE_SOURCE_PARITY.xlsx")
        wb.save(written[-1])
    except ImportError:
        pass
    try:
        import docx
        doc = docx.Document()
        doc.add_heading("NBC 105:2025 factor single source: parity table", 0)
        n_fail = sum(r["status"] != "PASS" for r in rows)
        doc.add_paragraph(f"{len(rows)} values checked, {n_fail} FAIL. A row passes when the copy, the constant and "
                          "the printed value in CODE_VALUE_LOCATORS.csv are equal. Status SOURCE_CHECKED for the "
                          "values only; no solver run, NOT engineering acceptance.")
        if len(written) > 1 and written[1].suffix == ".png":
            doc.add_picture(str(written[1]), width=docx.shared.Inches(6.3))
        cols = ("module", "attribute", "value", "locator_id", "table_or_figure", "printed_page", "pdf_page", "status")
        table = doc.add_table(rows=1, cols=len(cols))
        table.style = "Light Grid Accent 1"
        for cell, name in zip(table.rows[0].cells, cols):
            cell.text = name
        for r in rows:
            for cell, name in zip(table.add_row().cells, cols):
                cell.text = str(r[name]).replace("components.", "")
        written.append(out / "FACTOR_SINGLE_SOURCE_PARITY.docx")
        doc.save(written[-1])
    except ImportError:
        pass
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="folder for CSV, XLSX, DOCX and chart")
    args = ap.parse_args(argv)
    rows = parity_rows()
    fails = [r for r in rows if r["status"] != "PASS"]
    print(f"{len(rows)} values checked, {len(fails)} FAIL")
    for r in fails:
        print("FAIL", r["module"], r["attribute"], r["value"], "!=", r["printed_value"], r["locator_id"])
    if args.out:
        for p in write_outputs(rows, Path(args.out)):
            print("wrote", p)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
