"""Publish the coupled-wall check: degree of coupling, pier forces, coupling beams, lintel-model comparison.

[REF docs/source/components/validation/coupled_wall_report.py.md]
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from components.validation.stiffness_conditioning_report import _jsonable
from components.validation.stiffness_sensitivity_report import _project

READ_FIRST = (
    "Elastic NBC 105:2025 screen, earthquake load only, not engineering acceptance. Pier forces are integrated "
    "from the wall element end forces at horizontal cuts at every floor level; coupling-beam shear is the "
    "mid-span cut of the shell lintel or the force in the mid-span spring of the beam-hinge lintel. The degree "
    "of coupling uses the equivalent static (ESM) load case; design forces use the response spectrum (CQC) with "
    "the section 7.5 force scale; rotations are multiplied by R_mu (section 5.5.1.1) and not scaled. The "
    "Annex A section 5.5.2(a) trigger uses the earthquake-only shear stress over the gross section tw x D. The "
    "Naish 2013 Table 5 rotation screen uses a demand-based candidate strength (Vn = V/0.87): installed "
    "reinforcement is not known, so it shows the plastic rotation an R_mu design implies, not a capacity check. "
    "Gravity, P-Delta and accidental eccentricity are not included. 32 physical supports; the 44 shear-wall "
    "mesh points stay shell nodes.")
SUMMARY_COLUMNS = ("export", "lintel_model", "axis", "T1_s", "esm_base_shear_kN", "rsa_base_shear_kN", "force_scale",
                   "mass_ratio", "first_mode_90", "dc_base", "dc_max", "wall_shear_share_base",
                   "wall_overturning_share_base", "lintels_diagonals_required", "max_tau_ve_mpa",
                   "max_plastic_over_a", "status")
DC_COLUMNS = ("export", "lintel_model", "axis", "level", "z_m", "storey_shear_kN", "wall_shear_kN", "wall_shear_share",
              "applied_overturning_kNm", "wall_overturning_kNm", "wall_overturning_share", "pier_moment_sum_kNm",
              "axial_couple_kNm", "degree_of_coupling", "note")
PIER_COLUMNS = ("export", "lintel_model", "axis", "pier", "level", "z_m", "esm_N_kN", "esm_beam_shear_sum_kN",
                "beam_transfer_ratio", "rsa_V_kN", "rsa_N_kN", "rsa_M_kNm")
BEAM_COLUMNS = ("export", "lintel_model", "object", "story", "spandrel", "z_bottom_m", "left_pier", "right_pier",
                "v_esm_X_kN", "v_esm_Y_kN", "v_rsa_X_kN", "v_rsa_Y_kN", "governing_axis", "v_design_kN",
                "tau_ve_mpa", "trigger_tau_mpa", "trigger_shear_kN", "diagonals_required", "fck_mpa", "fck_source",
                "rotation_design_rad", "rotation_design_max_axis_rad", "vn_candidate_kN", "yield_rotation_rad",
                "plastic_rotation_rad", "naish_a_rad", "naish_b_rad", "plastic_over_a", "plastic_over_b",
                "rotation_basis", "rotation_screen")
COMPARE_COLUMNS = ("export", "object", "story", "spandrel", "z_bottom_m", "reference_model", "model",
                   "v_design_reference_kN", "v_design_model_kN", "ratio")
MODE_COLUMNS = ("export", "lintel_model", "mode", "period_s")


def tables(result):
    """Flat rows for every output table. [REF docs/source/components/validation/coupled_wall_report.py.md]"""
    out = {k: [] for k in ("summary", "dc", "piers", "beams", "compare", "modes")}
    for run in result["runs"]:
        tag = dict(export=run["export"], lintel_model=run["lintel_model"])
        for mode, period in enumerate(run["periods_s"], 1):
            out["modes"].append(dict(tag, mode=mode, period_s=period))
        for axis, esm in run["esm"].items():
            rows = esm["rows"]
            out["dc"] += [dict(tag, axis=axis, **{k: v for k, v in r.items() if k != "piers"}) for r in rows]
            dcs = [r["degree_of_coupling"] for r in rows if r["degree_of_coupling"] is not None and not r["note"]]
            rsa = run["rsa"][axis]
            beams = [b for b in run["lintels"] if b["governing_axis"] == axis]
            out["summary"].append(dict(
                tag, axis=axis, T1_s=esm["period_s"], esm_base_shear_kN=esm["base_shear_kN"],
                rsa_base_shear_kN=rsa["base_shear_kN"], force_scale=rsa["force_scale"], mass_ratio=rsa["mass_ratio"],
                first_mode_90=rsa["first_mode_90"], dc_base=rows[0]["degree_of_coupling"],
                dc_max=max(dcs) if dcs else None, wall_shear_share_base=rows[0]["wall_shear_share"],
                wall_overturning_share_base=rows[0]["wall_overturning_share"],
                lintels_diagonals_required=sum(1 for b in beams if b["diagonals_required"]),
                max_tau_ve_mpa=max((b["tau_ve_mpa"] for b in beams), default=None),
                max_plastic_over_a=max((b["plastic_over_a"] for b in beams if b.get("plastic_over_a") is not None),
                                       default=None),
                status=run["status"] if rsa["mass_90_met"] else run["status"] + "; MODAL_MASS_BELOW_90_PERCENT"))
        out["piers"] += [dict(tag, **r) for r in run["piers_by_level"]]
        out["beams"] += [dict(tag, **r) for r in run["lintels"]]
    by_export = {}
    for run in result["runs"]:
        by_export.setdefault(run["export"], {})[run["lintel_model"]] = run
    for export, runs in by_export.items():
        reference = "SHELL" if "SHELL" in runs else None
        if reference is None:
            continue
        base = {b["object"]: b for b in runs[reference]["lintels"]}
        for model, run in runs.items():
            if model == reference:
                continue
            for b in run["lintels"]:
                r = base[b["object"]]
                out["compare"].append(dict(export=export, object=b["object"], story=b["story"], spandrel=b["spandrel"],
                                           z_bottom_m=b["z_bottom_m"], reference_model=reference, model=model,
                                           v_design_reference_kN=r["v_design_kN"], v_design_model_kN=b["v_design_kN"],
                                           ratio=b["v_design_kN"] / r["v_design_kN"] if r["v_design_kN"] else None))
    return out


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    runs = result["runs"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.5), dpi=150)
    for run in runs:
        label = f"{Path(run['export']).name} {run['lintel_model']}"
        rows = run["esm"]["X"]["rows"]
        dc = [r for r in rows if r["degree_of_coupling"] is not None and not r["note"]]
        axes[0].plot([r["degree_of_coupling"] for r in dc], [r["z_m"] for r in dc], marker=".", ls="none", label=label)
        axes[1].plot([r["wall_overturning_kNm"] / 1000 for r in rows], [r["z_m"] for r in rows], marker=".",
                     label=f"{label} walls")
        for spandrel in sorted({b["spandrel"] for b in run["lintels"]})[:1]:
            beams = sorted((b for b in run["lintels"] if b["spandrel"] == spandrel), key=lambda b: b["z_bottom_m"])
            axes[2].plot([b["v_design_kN"] for b in beams], [b["z_bottom_m"] for b in beams], marker=".",
                         label=f"{label} {spandrel}")
    first = runs[0]["esm"]["X"]["rows"]
    axes[1].plot([r["applied_overturning_kNm"] / 1000 for r in first], [r["z_m"] for r in first], color="black",
                 ls="--", lw=0.8, label="applied (ESM X)")
    trigger = {round(b["trigger_shear_kN"]) for run in runs for b in run["lintels"]}
    for value in sorted(trigger):
        axes[2].axvline(value, color="red", ls="--", lw=0.8, label=f"Annex A 5.5.2(a) trigger {value:.0f} kN")
    axes[0].set_xlabel("Degree of coupling (ESM, X); reversed or <5 % rows omitted")
    axes[1].set_xlabel("Overturning moment (MNm), ESM X: walls and applied")
    axes[1].axvline(0.0, color="grey", lw=0.6)
    axes[2].set_xlabel("Coupling-beam design shear (kN)")
    for ax in axes:
        ax.set_ylabel("Height (m)")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, folder):
    """Write every output into folder. Returns the written paths. [REF docs/source/components/validation/coupled_wall_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    t = tables(result)
    written = [atomic_json(folder / "Coupled_Wall_Check.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"), read_first=READ_FIRST,
                                result=_jsonable(result)))]
    for name, key, cols in (("Summary.csv", "summary", SUMMARY_COLUMNS), ("Degree_Of_Coupling.csv", "dc", DC_COLUMNS),
                            ("Pier_Forces.csv", "piers", PIER_COLUMNS), ("Coupling_Beams.csv", "beams", BEAM_COLUMNS),
                            ("Lintel_Model_Comparison.csv", "compare", COMPARE_COLUMNS), ("Modes.csv", "modes", MODE_COLUMNS)):
        written.append(write_table(folder / name, _project(t[key], cols), columns=cols))
    png = folder / "Coupled_Wall_Check.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[44] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, t, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[44] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, t, png, folder))
    return [Path(p) for p in written]


def _workbook(result, t, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Inputs"
    ws.append(["key", "value"])
    for key, value in sorted(result["spectrum"].items()):
        ws.append([key, value])
    for key in ("lintel_models", "modes", "fy_mpa", "alpha_deg"):
        ws.append([key, json.dumps(result.get(key))])
    for title, key, cols in (("Summary", "summary", SUMMARY_COLUMNS), ("Degree of coupling", "dc", DC_COLUMNS),
                             ("Pier forces", "piers", PIER_COLUMNS), ("Coupling beams", "beams", BEAM_COLUMNS),
                             ("Lintel model comparison", "compare", COMPARE_COLUMNS), ("Modes", "modes", MODE_COLUMNS)):
        sheet = wb.create_sheet(title)
        sheet.append(list(cols))
        for r in _project(t[key], cols):
            sheet.append([r[c] if not isinstance(r[c], (list, dict)) else json.dumps(r[c]) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "Coupled_Wall_Check.xlsx")
    return folder / "Coupled_Wall_Check.xlsx"


def _word(result, t, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Coupled shear walls with openings", level=1)
    doc.add_paragraph(READ_FIRST)
    doc.add_paragraph("Spectrum: " + ", ".join(f"{k} {v}" for k, v in sorted(result["spectrum"].items())))
    doc.add_picture(str(png), width=Inches(6.5))
    cols = ("export", "lintel_model", "axis", "dc_base", "wall_overturning_share_base", "force_scale",
            "lintels_diagonals_required", "max_tau_ve_mpa", "max_plastic_over_a", "status")
    doc.add_heading("Summary", level=2)
    table = doc.add_table(rows=1, cols=len(cols))
    table.style = "Light Grid Accent 1"
    for cell, head in zip(table.rows[0].cells, cols):
        cell.text = head
    for r in t["summary"]:
        for cell, c in zip(table.add_row().cells, cols):
            v = r.get(c)
            cell.text = f"{v:.4g}" if isinstance(v, float) else str(Path(v).name if c == "export" else v if v is not None else "")
    doc.add_paragraph("Full tables: Coupled_Wall_Check.xlsx and the CSV files. Method and limits: "
                      "docs/programs/COUPLED_WALL_CHECK.md.")
    doc.save(folder / "Coupled_Wall_Check.docx")
    return folder / "Coupled_Wall_Check.docx"
