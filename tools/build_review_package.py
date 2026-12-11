"""Build TO_BE_REVIEWED/: copies of every item a human must review, plus an index (JSON, XLSX, DOCX).

Each row answers what / how / where / when / why / whose / citation / values / review comment.
Usage: python tools/build_review_package.py --out TO_BE_REVIEWED [--scratch <dir with run outputs>]
[REF docs/validation/20261211_REVIEW_PACKAGE.md]
"""
from __future__ import annotations
import argparse, hashlib, json, shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]
D = "2026-12-11"

def rows(sc):
    P = "engineering/proposals/fvd_tan2014_lot2_storey3/"
    runs = sc / "runs"
    return [
     dict(id="01", group="FVD", src=P+"lot2_fvd_candidate_UNREVIEWED.json", name="FVD lot 2 candidate (unsigned)",
          what="20 viscous-damper diagonals replacing storey-3 outrigger (CO) braces: X 8, Y 12; alpha 1.",
          how="fvd_lot2_setup.candidate_lot2: role classification, Tan 2014 optimum Cd, K from L158 series damper-brace rule, screen_linear_fvd.",
          where="Tan 2014 Eqs. 11, 12, 29 (Cd); De Domenico & Hajirasouliha 2021 Eq. 12-15 (K).",
          when="2026-12-10, model hash e57279466f780998, first period 2.4012 s (OpenSees modal, ULS, Y mode 1).",
          why="Literature-only damper values; ETABS FVD/FVD1 definitions are not a source.",
          whose="Tan, Fang, Zhou (L116, EEEV 13(2) 293-304, doi 10.1007/s11803-014-0231-3); De Domenico, Hajirasouliha (L158, doi 10.1007/s10518-021-01152-7). Claude computed; reviewer: pending.",
          values="X: Cd 734,889 kN s/m, K 467,993 kN/m, zeta_max 0.076. Y: Cd 658,870, K 455,211, zeta_max 0.088.",
          check="Forces are tens of MN per diagonal; capacity, stroke, temperature, fatigue unchecked. Check against a catalogue; vary Cd as a documented sensitivity."),
     dict(id="02", group="FVD", src=None, gen="lot2_ASSUMED_signed", name="FVD lot 2 marked 'assumed verified' (used in the smoke run)",
          what="Same 20 devices with weight_reviewed true so the activation gate accepts them.",
          how="sign_off_lot2 with reviewer 'Thesis author (assumed verified by chat instruction)'.",
          where="Chat instruction 2026-12-11: 'assumed verified and run'.",
          when=D, why="Allow the FVD 0.5 s exploratory run before a formal review.",
          whose="Assumption by the thesis author via chat; NOT an independent review. Claude executed it.",
          values="Identical to row 01; active true.",
          check="Replace with your own signed file after review. Results from it are exploratory only."),
     dict(id="03", group="Run setup", src="engineering/run_configs/RunConfig_KOBE_FULL_FVD_LOT2_EXPLORATORY_20261211.json", name="Full-record Kobe run config (FVD lot 2)",
          what="Headless config for the full 40.94 s Kobe record, XY+YX, nonlinear walls, dt 0.01 s.",
          how="Copied from the 2026-12-02 exploratory template; dt_s 0.01 (NBC 105:2025 9.3.2.4 allows it here); model_folder/output_dir left EDIT_ME.",
          where="tools/run_nltha_headless.py; Kobe pair passes soil_c_nltha_suite.verify_runner_pair.",
          when=D, why="One complete NLTHA run after the 0.5 s checks.", whose="Repo template; Claude edit.",
          values="dt 0.01, scale 1.0, damping 0.025 (not 5%), material_basis PEER_2015_12_SINGLE_SOURCE, brace fy 345 MPa, b 0.01.",
          check="Brace fy 345 MPa/b 0.01 is a USER_OVERRIDE, not from a paper. Confirm or give a source."),
     dict(id="04", group="Results", src=None, gen="smoke_md", name="0.5 s smoke results, all events (baseline)",
          what="Kobe, Northridge, Hector, Kocaeli, Chi-Chi XY+YX finished 0.5 s; Landers/Gorkha lost; Loma Prieta record mismatch.",
          how="tools/run_nltha_headless.py run, container, 2 parallel.", where="docs/validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md",
          when="2026-12-10/11", why="Check the model before a full run.", whose="Claude run; model OpenSeesPy 3.8.0.0.",
          values="51 states (dt 0.01) or 101 (dt 0.005), 0 failed attempts, TRUNCATED_DIAGNOSTIC.", check="Not full-record, not ETABS-equivalent."),
     dict(id="05", group="Results", src=None, gen="fvd_summary", name="FVD 0.5 s run summary (Kobe, XY+YX)",
          what="Exploratory_Summary.json of the run with FVD lot 2 active.", how="Headless run on a model copy holding the lot as OpenSees_Element_Overrides_V125.json.",
          where="Scratch run folder (copied here).", when=D, why="Check dampers run in the model.", whose="Claude run.",
          values="XY and YX: TRUNCATED_DIAGNOSTIC, 51 states, 0 failed attempts, 0.5 s. Note: docs/validation/20261211_FVD_LOT2_0P5S_KOBE_RESULT.md", check="Check damper force/velocity histories before trusting."),
     dict(id="06", group="Results", src=None, gen="xonly_summary", name="X-only re-test summary",
          what="Kobe XY only, 0.5 s, nonlinear walls: completed, 0 failed attempts.", how="Headless run.", where="Scratch run folder (copied here).",
          when=D, why="Re-check the reported first-step wall failure.", whose="Claude run.",
          values="51 states, 50 attempts, no rejection.", check="Failure not reproduced; the original failing setup may differ."),
     dict(id="07", group="Materials", src=None, gen="assumptions", name="Material and section assumptions of the run",
          what="Frame, wall, brace materials and reinforcement templates used.", how="Exported by the runner (ASSUMPTIONS_NOT_DESIGN.json).",
          where="PEER Report 2015/12 Appendix B.3 (Kolozvari, Orakcal, Wallace; L006): concrete fpcc/epcc, Steel02; walls E_SFI_MVLEM_3D+ConcreteCM/SteelMPF/FSAM.",
          when=D, why="Direct literature values instead of project calibration.", whose="L006 authors; reinforcement layouts are repo templates (Claude/earlier sessions).",
          values="Beam 600x800 and Col 1100x1100 templates: cover fc 35, core fcc 44.1, fy 550, E 200000 MPa; 112 SHS braces corotTruss/Steel01 Fy 345, b 0.01.",
          check="Bar layouts are ILLUSTRATIVE, not the project schedule. Wall boundary reinforcement is NOT mapped from your drawings."),
     dict(id="08", group="Materials", src=None, gen="section_basis", name="Section-by-section basis table",
          what="Per-section research template and assignment status.", how="Runner export NLTHA_Literature_Section_Basis.json.", where="Same as row 07.",
          when=D, why="Show which section got which template.", whose="As row 07.", values="See file.", check="Status RESEARCH_TEMPLATE_UNCALIBRATED."),
     dict(id="09", group="Records", src=None, gen="provenance", name="Ground-motion pair provenance (Kobe)",
          what="SeismoMatch source provenance and hash of the Kobe X/Y pair.", how="Runner export.", where="Input_Records_V141/RSN1120_KOBE_TAK000.",
          when=D, why="Registered pair gate.", whose="PEER NGA record RSN1120; SeismoMatch matching.",
          values="SHA-256 A a27d71b1..., B 19e92567...", check="Scale-log verification and a named reviewer are still needed for the production gate."),
     dict(id="10", group="Governance", src="docs/validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md", name="Smoke-results note", what="Written summary of row 04.",
          how="Claude from run summaries.", where="Repo.", when=D, why="Evidence record.", whose="Claude.", values="See file.", check="Review wording for overstatement."),
     dict(id="11", group="Governance", src="docs/validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md", name="First full exploratory run guide",
          what="Why the GUI gate refuses and the headless route steps.", how="Claude from the gate code.", where="components/model/readiness.py",
          when="2026-12-10", why="Explain the production-gate block.", whose="Claude.", values="Steps: preflight, 0.05 s trial, plan, run --allow-long.", check="Production gate stays unmet (approved_for_nltha, project_material_calibration)."),
    ]

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="TO_BE_REVIEWED"); ap.add_argument("--scratch", required=True)
    o = ap.parse_args(); out = (R/o.out); sc = Path(o.scratch)
    if out.exists(): shutil.rmtree(out)
    (out/"files").mkdir(parents=True)
    gen = {"lot2_ASSUMED_signed": sc/"fvd/lot2_ASSUMED_signed.json", "smoke_md": R/"docs/validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md",
           "fvd_summary": sc/"fvd/out/Exploratory_Summary.json", "xonly_summary": sc/"xonly2/out/Exploratory_Summary.json",
           "assumptions": sc/"runs/Kobe/out/ASSUMPTIONS_NOT_DESIGN.json", "section_basis": sc/"runs/Kobe/out/NLTHA_Literature_Section_Basis.json",
           "provenance": sc/"runs/Kobe/out/SeismoMatch_Source_Provenance.json"}
    index = []
    for r in rows(sc):
        s = (R/r["src"]) if r.get("src") else gen[r["gen"]]
        if not s.exists(): r["file"] = None; r["sha256_16"] = None; r["note"] = "SOURCE FILE MISSING"; index.append(r); continue
        dst = out/"files"/f'{r["id"]}_{s.name}'; shutil.copy2(s, dst)
        r["file"] = f"files/{dst.name}"; r["sha256_16"] = sha(dst); r["reviewer_comment"] = ""; r["decision"] = "PENDING"
        r.pop("src", None); r.pop("gen", None); index.append(r)
    cols = ["id","group","name","file","what","how","where","when","why","whose","values","check","sha256_16","decision","reviewer_comment"]
    (out/"REVIEW_INDEX.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    import openpyxl
    from openpyxl.styles import Alignment, Font
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Review index"; ws.append(cols)
    for c in ws[1]: c.font = Font(bold=True)
    for r in index:
        ws.append([r.get(c) for c in cols])
        if r.get("file"):
            cell = ws.cell(row=ws.max_row, column=cols.index("file")+1); cell.hyperlink = r["file"]; cell.font = Font(color="0563C1", underline="single")
    for i, c in enumerate(cols, 1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 14 if c in ("id","group","sha256_16","decision") else 38
    for row in ws.iter_rows(min_row=2):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(out/"REVIEW_INDEX.xlsx")
    import docx
    d = docx.Document(); d.add_heading("Items to be reviewed", 0)
    d.add_paragraph(f"Generated {D}. All results are EXPLORATORY; nothing here is engineering acceptance. Links open the copy in files/.")
    for r in index:
        d.add_heading(f'{r["id"]}  {r["name"]}', 2)
        if r.get("file"):
            p = d.add_paragraph("File: "); p.add_run(r["file"] + "  (sha256 " + r["sha256_16"] + ")")
        for k, lab in [("what","What"),("how","How obtained"),("where","Where from"),("when","When"),("why","Why"),("whose","Whose"),("values","Values"),("check","Review points")]:
            p = d.add_paragraph(); p.add_run(lab + ": ").bold = True; p.add_run(r.get(k) or "")
        p = d.add_paragraph(); p.add_run("Decision: PENDING    Comment: ").bold = True
    d.save(out/"REVIEW_INDEX.docx")
    (out/"README.md").write_text("# TO_BE_REVIEWED\n\nOpen `REVIEW_INDEX.xlsx` (hyperlinked), `REVIEW_INDEX.docx` or `REVIEW_INDEX.json`. Copies are in `files/`. Fill Decision and Comment; set nothing as approved on anyone's behalf.\n\nBack to the [NLTHA workflow hub](../docs/00_NLTHA_WORKFLOW_HUB.md). Builder: [guide](../docs/validation/20261211_REVIEW_PACKAGE.md).\n", encoding="utf-8")
    print(len(index), "rows;", sum(1 for r in index if not r.get("file")), "missing")

if __name__ == "__main__": main()
