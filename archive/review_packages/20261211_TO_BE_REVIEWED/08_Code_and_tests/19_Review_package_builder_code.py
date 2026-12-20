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
     dict(id="06", group="Results", src=None, gen="xonly_summary", name="XY-orientation baseline 0.5 s summary (not an X-only test)",
          what="Kobe orientation XY, both components active, 0.5 s, nonlinear walls: completed, 0 failed attempts.", how="Headless run.", where="Scratch run folder (copied here).",
          when=D, why="Intended as the X-only re-test but used diagnostic_excitation XY (both components); corrected.", whose="Claude run.",
          values="51 states, 50 attempts, no rejection.", check="Does NOT test the X-only failure. A run with diagnostic_excitation X is still needed."),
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
     dict(id="11", group="Governance", src="docs/validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md", name="First full exploratory run guide",
          what="Why the GUI gate refuses and the headless route steps.", how="Claude from the gate code.", where="components/model/readiness.py",
          when="2026-12-10", why="Explain the production-gate block.", whose="Claude.", values="Steps: preflight, 0.05 s trial, plan, run --allow-long.", check="Production gate stays unmet (approved_for_nltha, project_material_calibration)."),
         dict(id="12", group="Results", src="docs/validation/20261211_FVD_LOT2_10S_KOBE_FAILURE.md", name="FVD 0-10 s failure note",
          what="Both orientations failed at about 2.5 s: only the 20 FVD diagonals went non-finite.", how="Claude from FAILED.json and First_Step_Failure_Evidence.json.",
          where="Repo docs/validation.", when=D, why="Record the failure honestly.", whose="Claude run and note.",
          values="XY failed at 2.58 s, YX at 2.50 s, dt 0.01, Newton 40 iterations.", check="Cause inside the damper not yet identified; do not read as a wall failure."),
     dict(id="13", group="Results", src="docs/validation/20261211_FVD_LOT2_10S_FAILURE_EVIDENCE.json", name="FVD 0-10 s failure evidence (JSON)",
          what="Per-orientation failure time, element tags that went non-finite.", how="Extracted from runner evidence files.", where="Repo docs/validation.",
          when=D, why="Machine-readable evidence.", whose="Claude.", values="20 non-finite elements (tags 103809-103862), 0 non-finite nodes.", check="Compare with a no-damper run to the same time."),
     dict(id="14", group="Results", src="docs/validation/20261211_FVD_LOT2_0P5S_DEVICE_PEAKS.json", name="FVD 0.5 s per-device peaks",
          what="Peak force, velocity, displacement for each of the 20 devices, XY and YX.", how="Computed from Device_Accepted_Step_History.csv.", where="Repo docs/validation.",
          when=D, why="Damper-history inspection.", whose="Claude.", values="Max force 74.9 kN (XY), 59.8 kN (YX); max velocity 0.55 mm/s.", check="Window is before the strong motion: not a performance test."),
     dict(id="15", group="Literature", src="docs/validation/20261211_LITERATURE_GAP_PLAN.md", name="Literature gap plan",
          what="45 references no code cites, classified.", how="tools/build_literature_gap_plan.py from the master index and code map.", where="LITERATURE/MASTER_LITERATURE_INDEX.csv; docs/validation/LITERATURE_CODE_MAP.csv.",
          when=D, why="Make uncited literature explicit.", whose="Reference authors per master index; classification by Claude.", values="28 background, 9 code-clause, 5 candidates, 3 review.", check="Confirm the five implementation candidates."),
     dict(id="16", group="FVD", src="engineering/proposals/fvd_tan2014_lot2_storey3/README.md", name="FVD lot 2 proposal README",
          what="Caution and your sign-off steps for the candidate lot.", how="Claude.", where="Repo engineering/proposals.", when="2026-12-10", why="Explain what must be checked before signing.",
          whose="Claude.", values="See README table.", check="Capacity, stroke, temperature, fatigue."),
     dict(id="17", group="Code", src="components/nonlinear_time_history/headless_run_tab.py", name="Headless exploratory run tab (code)", what="Tk tab and pure helpers that run preflight, plan and run of tools/run_nltha_headless.py.", how="Written and tested by Claude in this session.", where="Repo components/nonlinear_time_history/headless_run_tab.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="7 tests in tests/test_headless_run_tab.py", check="Never sets approval; labels results EXPLORATORY."),
     dict(id="18", group="Code", src="components/sections/fvd_lot2_setup.py", name="FVD lot 2 setup (code)", what="Builds the Tan 2014 candidate lot and the sign-off function.", how="Written and tested by Claude in this session.", where="Repo components/sections/fvd_lot2_setup.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="4 tests in tests/test_fvd_lot2_setup.py", check="sign_off_lot2 refuses placeholder reviewer names."),
     dict(id="19", group="Code", src="tools/build_review_package.py", name="Review package builder (code)", what="Generates this folder, xlsx, docx, json, html and figures.", how="Written and tested by Claude in this session.", where="Repo tools/build_review_package.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="Reproducible from the scratch run folder.", check="Row metadata is hand-written in rows(); check wording."),
     dict(id="20", group="Code", src="tools/build_literature_gap_plan.py", name="Literature gap plan builder (code)", what="Classifies the 45 uncited references.", how="Written and tested by Claude in this session.", where="Repo tools/build_literature_gap_plan.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="Reads master index and code map only.", check="Classification rules are keyword based."),
     dict(id="21", group="Code", src="components/validation/etabs_comparison.py", name="ETABS comparison window (code, column widths)", what="Fixes the truncated ETABS_DATA_NOT_LOADED status column.", how="Written and tested by Claude in this session.", where="Repo components/validation/etabs_comparison.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="tests/test_comparison_missing_native_status.py", check="Status semantics unchanged."),
     dict(id="22", group="Code", src="tests/test_fvd_lot2_setup.py", name="FVD lot 2 tests", what="Mechanics tests with the V138 worked-example model data.", how="Written and tested by Claude in this session.", where="Repo tests/test_fvd_lot2_setup.py.", when=D,
          why="Part of the NLTHA completion workflow.", whose="Claude; for review by the thesis author.", values="The reviewer string 'Test Person' tests mechanics only.", check="Not an engineering sign-off."),
     dict(id="23", group="Literature", src="docs/validation/20261211_PERIOD_AND_BRACE_STEEL_LITERATURE_CHECK.md", name="Period mismatch and brace steel literature check",
          what="Tests whether the Cd period mismatch and the brace steel values hold against literature.", how="Re-ran screen_linear_fvd at three periods; tan2014_tune_cd with matched EI; web search of ASTM A500 and IS 4923.",
          where="Tan 2014 (L116), L158 K rule; ASTM A500 via Steel Tube Institute and Atlas Tube; IS 4923 listings (not opened).", when=D, why="Resolve the two inconsistencies the audit left open.",
          whose="Tan, Fang, Zhou 2014; De Domenico and Hajirasouliha 2021; ASTM; BIS; analysis by Claude. EI matching is an assumption.",
          values="Cd identical at 2.4012/2.0388/2.0055 s; K +3.8 %; zeta_max 2.2-3.7 % when EI matched (screen 7.6/8.8 %); A500 Gr C rect 345 MPa nominal min; IS 4923 YSt 310/355.",
          check="Standards were not opened; confirm against the BIS and ASTM texts and the project grade."),
     dict(id="24", group="FVD", src="engineering/proposals/fvd_tan2014_lot2_storey3_runperiod_SIGNED_TESTRUN/lot2_fvd_runperiod_SIGNED_TESTRUN_ONLY.json", name="FVD lot 2, run-period, SIGNED for test run only",
          what="20 FVD diagonals, Tan 2014 Cd, K from the run-model period 2.0388 s; weight_reviewed true, active.",
          how="fvd_lot2_setup candidate (period 2.0388, MESH_04 model data) then sign-off CLI.", where="Tan 2014 (L116) Cd; L158 K rule.",
          when=D, why="Your instruction: sign it if taken as literature for the test run.",
          whose="Signed on the thesis author's instruction (reviewer text says so); NOT an independent engineering review. Claude executed it.",
          values="X Cd 734,889, K 485,838; Y Cd 658,870, K 474,104 (kN s/m, kN/m).",
          check="Capacity: 20-98 catalogue 750 kN devices per diagonal at 0.02-0.1 m/s. Replace with your own signature when reviewed."),
     dict(id="25", group="Run setup", src="engineering/run_configs/RunConfig_KOBE_FULL_NBC105_RAYLEIGH_D25_WALL_20261211.json", name="Run config: NBC 105:2025 Rayleigh set-up and D25@200 wall fallback",
          what="Explicit damping reference modes [1,20], 2.5 % inherent damping (cap 5 % per 8.1.1.5; hysteresis counted per 9.3.1.5), T1/Tn90 evidence, wall rho 0.008181 from 25 mm @200 two curtains.",
          how="Config only; plan accepted; damping audit passes dt bound 0.01 s.", where="docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md (8.1.1.5, 9.3.1.5, 9.3.2.4, read from your PDF in an earlier session).",
          when=D, why="Your instruction: Rayleigh per NBC 105:2025; wall fallback when no schedule.", whose="Claude set-up on your instruction; clause wording unverified.",
          values="zeta 0.025, modes 1 and 20 (2.0055 s, 0.1400 s), rho 0.00818123 both directions.", check="Clause reading comes from the earlier PDF review (NLTHA_READINESS_REFERENCE_MAP); not run yet. My first 5 % version was wrong and is corrected."),
     dict(id="26", group="Governance", src="docs/validation/20261211_NBC105_RAYLEIGH_PERIODS_WALL_FALLBACK_FVD_TESTRUN_SIGN.md", name="Rayleigh, one period register, wall fallback, test-run sign-off",
          what="Explains items 24 and 25 and the adopted period convention.", how="Written from repo audit files.", where="See the note.", when=D, why="Close the inconsistencies you listed.",
          whose="Claude; for your review.", values="Run T1 2.0388 s adopted; Cd unchanged; K +3.8 %.", check="Boundary-zone lengths are still undefined; no boundary map was built."),
     dict(id="27", group="Literature", src="docs/validation/20261211_FVD_BRB_CAPACITY_AND_QUALIFICATION_SCREEN.md", name="FVD/BRB capacity and qualification screen",
          what="Capacity, stroke, temperature, fatigue and BRB qualification from repo literature.", how="tools/fvd_brb_capacity_check.py.", where="Korkmaz and Kircil 2026 Table 4 (L010); Guerrero Bobadilla (L012); Aguaguina 2019 (L054).",
          when=D, why="Your instruction: do as per available research papers.", whose="Papers as cited; Claude screen.", values="Cd needs 20-98 devices of 750 kN per diagonal; temperature and fatigue MISSING.",
          check="Vendor test data needed for temperature and fatigue."),
    ]

FOLDERS = {"FVD": "01_FVD_dampers", "Run setup": "02_Run_setup", "Results": "03_Results", "Materials": "04_Materials_and_sections",
           "Records": "05_Ground_motion", "Literature": "06_Literature", "Governance": "07_Governance", "Code": "08_Code_and_tests"}


def _fix_links(src, dst):
    """Rewrite relative links of a copied Markdown file so they still point at the original repo files."""
    import re, os
    src, dst = Path(src), Path(dst)
    if src.suffix != ".md": return
    text = dst.read_text(encoding="utf-8")
    def fix(m):
        url = m.group(2)
        if re.match(r"(https?:|mailto:|#|<)", url): return m.group(0)
        target, _, frag = url.partition("#")
        if not target: return m.group(0)
        real = (src.parent / target).resolve()
        if not real.exists(): return m.group(0)
        rel = os.path.relpath(real, dst.parent.resolve()).replace(os.sep, "/")
        return f"[{m.group(1)}]({rel}{'#' + frag if frag else ''})"
    dst.write_text(re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", fix, text), encoding="utf-8")

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]

def _load(p): return json.loads(Path(p).read_text(encoding="utf-8"))

def figures(out, sc):
    """Write PNG figures under visuals/. [REF docs/validation/20261211_REVIEW_PACKAGE.md]"""
    import csv, collections
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    v = out/"visuals"; v.mkdir(); made = []
    lot = _load(R/"engineering/proposals/fvd_tan2014_lot2_storey3/lot2_fvd_candidate_UNREVIEWED.json")["assignments"]
    fr = sorted(lot, key=lambda k: int(k.split(":")[1]))
    col = ["#1f77b4" if lot[k]["screen_direction"] == "X" else "#d95f02" for k in fr]
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    ax[0].bar(range(len(fr)), [lot[k]["parameters"]["Cd"]/1e3 for k in fr], color=col); ax[0].set_title("Cd per diagonal (x1000 kN s/m)")
    ax[1].bar(range(len(fr)), [lot[k]["parameters"]["K"]/1e3 for k in fr], color=col); ax[1].set_title("K (x1000 kN/m)  blue X, orange Y")
    for a in ax: a.set_xticks(range(len(fr))); a.set_xticklabels([k.split(":")[1] for k in fr], rotation=90, fontsize=7); a.set_xlabel("source frame")
    fig.tight_layout(); fig.savefig(v/"fig1_fvd_lot2_parameters.png", dpi=130); plt.close(fig); made.append("fig1_fvd_lot2_parameters.png")
    fo = sc/"fvd/out"
    if fo.exists():
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
        for j, o in enumerate(("XY", "YX")):
            rows = list(csv.DictReader(open(fo/o/"Device_Accepted_Step_History.csv", encoding="utf-8-sig")))
            dev = collections.defaultdict(list)
            for r in rows: dev[r["source_frame"]].append(r)
            for f, l in dev.items():
                ax[j].plot([float(r["time_s"]) for r in l], [float(r["signed_force_kN"]) for r in l], lw=0.8)
            ax[j].set_title(f"{o}: device force, 0.5 s (20 devices)"); ax[j].set_xlabel("time (s)"); ax[j].set_ylabel("kN")
        fig.tight_layout(); fig.savefig(v/"fig2_fvd_0p5s_force_histories.png", dpi=130); plt.close(fig); made.append("fig2_fvd_0p5s_force_histories.png")
        fig, ax = plt.subplots(figsize=(5.2, 4))
        for o, c in (("XY", "#1f77b4"), ("YX", "#d95f02")):
            rows = list(csv.DictReader(open(fo/o/"Device_Accepted_Step_History.csv", encoding="utf-8-sig")))
            ax.scatter([float(r["relative_velocity_m_s"])*1e3 for r in rows], [float(r["signed_force_kN"]) for r in rows], s=4, c=c, label=o)
        ax.set_xlabel("relative velocity (mm/s)"); ax.set_ylabel("force (kN)"); ax.set_title("Force vs velocity, 0.5 s, all devices"); ax.legend()
        fig.tight_layout(); fig.savefig(v/"fig3_fvd_force_vs_velocity.png", dpi=130); plt.close(fig); made.append("fig3_fvd_force_vs_velocity.png")
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); ok = False
    for j, (o, c) in enumerate((("XY", "#1f77b4"), ("YX", "#d95f02"))):
        p = sc/f"fvd10_{o}/out/{o}/Building_Nonlinear_history.csv"
        if not p.exists(): continue
        rows = list(csv.DictReader(open(p, encoding="utf-8-sig"))); k = "Storey_25_UX_m" if o == "XY" else "Storey_25_UY_m"
        if rows and k in rows[0]:
            ax[j].plot([float(r["time_s"]) for r in rows], [float(r[k])*1e3 for r in rows], c=c); ok = True
        ax[j].axvline(2.58 if o == "XY" else 2.50, c="red", ls="--"); ax[j].set_title(f"{o}: roof displacement to failure (red = failure)"); ax[j].set_xlabel("time (s)"); ax[j].set_ylabel("mm")
    if ok: fig.tight_layout(); fig.savefig(v/"fig4_fvd_10s_roof_before_failure.png", dpi=130); made.append("fig4_fvd_10s_roof_before_failure.png")
    plt.close(fig)
    ev = [("Kobe", "OK", "OK"), ("Northridge", "OK", "OK"), ("Hector Mine", "OK", "OK"), ("Kocaeli", "OK", "OK"), ("Chi-Chi", "OK", "OK"),
          ("Landers", "LOST", "LOST"), ("Gorkha", "LOST", "LOST"), ("Loma Prieta", "RECORD", "RECORD")]
    cm = {"OK": "#2ca02c", "LOST": "#ff7f0e", "RECORD": "#d62728"}
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    for i, (n, a, b) in enumerate(ev):
        for j, s in enumerate((a, b)): ax.add_patch(plt.Rectangle((j, -i-1), 0.95, 0.9, color=cm[s])); ax.text(j+0.47, -i-0.55, s, ha="center", va="center", color="white", fontsize=8)
        ax.text(-0.1, -i-0.55, n, ha="right", va="center", fontsize=9)
    ax.set_xlim(-1.6, 2); ax.set_ylim(-9, 0.3); ax.axis("off"); ax.text(0.47, 0.1, "XY", ha="center"); ax.text(1.47, 0.1, "YX", ha="center")
    ax.set_title("Baseline 0.5 s smoke runs (OK = finished; LOST = container restart; RECORD = pair mismatch)", fontsize=7)
    fig.tight_layout(); fig.savefig(v/"fig5_smoke_run_matrix.png", dpi=130); plt.close(fig); made.append("fig5_smoke_run_matrix.png")
    gp = (R/"docs/validation/20261211_LITERATURE_GAP_PLAN.md").read_text(encoding="utf-8").splitlines()
    cnt = {l.split("|")[1].strip(): int(l.split("|")[2]) for l in gp if l.startswith("| ") and l.split("|")[2].strip().isdigit()}
    if cnt:
        fig, ax = plt.subplots(figsize=(5.6, 3.4)); ax.barh(list(cnt), list(cnt.values()), color="#4c78a8"); ax.set_title("Uncited literature (45 of 185) by class")
        for i, x in enumerate(cnt.values()): ax.text(x+0.3, i, str(x), va="center")
        fig.tight_layout(); fig.savefig(v/"fig6_literature_gap_classes.png", dpi=130); plt.close(fig); made.append("fig6_literature_gap_classes.png")
    stages = [("ETABS results saved", "OPEN"), ("Gravity (768 kN residual)", "OPEN"), ("Modal / ESM / MRSM", "DONE"), ("Literature values", "DONE"),
              ("FVD lot 2 candidate", "DONE"), ("0.5 s smoke, 5 of 8 events", "DONE"), ("FVD 0.5 s", "DONE"), ("FVD 0-10 s", "FAILED"), ("Full record (Windows)", "OPEN"), ("Production gate", "OPEN")]
    cc = {"DONE": "#2ca02c", "OPEN": "#9e9e9e", "FAILED": "#d62728"}
    fig, ax = plt.subplots(figsize=(11, 2.6))
    for i, (n, s) in enumerate(stages):
        ax.add_patch(plt.Rectangle((i*1.1, 0), 1.0, 1, color=cc[s])); ax.text(i*1.1+0.5, 0.55, n, ha="center", va="center", color="white", fontsize=6.5, wrap=True)
        ax.text(i*1.1+0.5, 0.15, s, ha="center", va="center", color="white", fontsize=7, weight="bold")
    ax.set_xlim(0, 11.2); ax.set_ylim(0, 1.2); ax.axis("off"); ax.set_title("NLTHA workflow status (exploratory; none is engineering acceptance)", fontsize=9)
    fig.tight_layout(); fig.savefig(v/"fig7_workflow_status.png", dpi=130); plt.close(fig); made.append("fig7_workflow_status.png")
    return made

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="TO_BE_REVIEWED"); ap.add_argument("--scratch", required=True)
    o = ap.parse_args(); out = (R/o.out); sc = Path(o.scratch)
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    gen = {"lot2_ASSUMED_signed": sc/"fvd/lot2_ASSUMED_signed.json", "smoke_md": R/"docs/validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md",
           "fvd_summary": sc/"fvd/out/Exploratory_Summary.json", "xonly_summary": sc/"xonly2/out/Exploratory_Summary.json",
           "assumptions": sc/"runs/Kobe/out/ASSUMPTIONS_NOT_DESIGN.json", "section_basis": sc/"runs/Kobe/out/NLTHA_Literature_Section_Basis.json",
           "provenance": sc/"runs/Kobe/out/SeismoMatch_Source_Provenance.json"}
    index = []
    for r in rows(sc):
        s = (R/r["src"]) if r.get("src") else gen[r["gen"]]
        folder = FOLDERS[r["group"]]
        if not s.exists(): r.update(file=None, sha256_16=None, folder=folder, decision="PENDING", reviewer_comment="", note="SOURCE FILE MISSING"); r.pop("src", None); r.pop("gen", None); index.append(r); continue
        (out/folder).mkdir(exist_ok=True); import re as _re; slug = _re.sub(r"[^A-Za-z0-9]+", "_", r["name"]).strip("_")[:60]; dst = out/folder/f'{r["id"]}_{slug}{s.suffix}'; shutil.copy2(s, dst); _fix_links(s, dst)
        r.update(file=f"{folder}/{dst.name}", sha256_16=sha(dst), folder=folder, decision="PENDING", reviewer_comment=""); r.pop("src", None); r.pop("gen", None); index.append(r)
    figs = figures(out, sc)
    cols = ["id","group","name","file","what","how","where","when","why","whose","values","check","sha256_16","decision","reviewer_comment"]
    lot = _load(R/"engineering/proposals/fvd_tan2014_lot2_storey3/lot2_fvd_candidate_UNREVIEWED.json")["assignments"]
    peaks = {}
    pj = R/"docs/validation/20261211_FVD_LOT2_0P5S_DEVICE_PEAKS.json"
    if pj.exists(): peaks = _load(pj)["data"]
    dev_rows = []
    for k in sorted(lot, key=lambda k: int(k.split(":")[1])):
        f = k.split(":")[1]; a = lot[k]; q = a["parameters"]; pxy = peaks.get("XY", {}).get(f, {}); pyx = peaks.get("YX", {}).get(f, {})
        dev_rows.append([f, a["screen_direction"], a["target"], q["Cd"], q["K"], q["alpha"], a["citation"], a["status"], pxy.get("peak_force_kN"), pxy.get("peak_velocity_m_s"), pyx.get("peak_force_kN"), pyx.get("peak_velocity_m_s"), "PENDING", ""])
    dcols = ["source_frame","screen_direction","target","Cd_kN_s_per_m","K_kN_per_m","alpha","citation","status","0.5s peak force XY kN","0.5s peak vel XY m/s","0.5s peak force YX kN","0.5s peak vel YX m/s","decision","reviewer_comment"]
    runs = [["Kobe","0.5 s baseline","XY, YX","finished","51 states, 0 failed"],["Northridge","0.5 s baseline","XY, YX","finished","51 states"],["Hector Mine","0.5 s baseline","XY, YX","finished","51 states"],
            ["Kocaeli","0.5 s baseline","XY, YX","finished","101 states (dt 0.005)"],["Chi-Chi","0.5 s baseline","XY, YX","finished","101 states (dt 0.005)"],
            ["Landers","0.5 s baseline","XY, YX","not finished","container restart"],["Gorkha","0.5 s baseline","XY, YX","not finished","container restart; needs processing review"],
            ["Loma Prieta","0.5 s baseline","XY, YX","not runnable","paired records differ in sample count"],["Kobe","0.5 s baseline, orientation XY, both components","XY","finished","51 states; NOT an X-only excitation test"],
            ["Kobe","0.5 s FVD lot 2 (assumed verified)","XY, YX","finished","51 states, 0 failed, max force 74.9 / 59.8 kN"],
            ["Kobe","0-10 s FVD lot 2","XY","FAILED at 2.58 s","20 FVD elements non-finite, nodes finite"],["Kobe","0-10 s FVD lot 2","YX","FAILED at 2.50 s","same"]]
    openi = [["Wall boundary reinforcement","Repo templates only (PEER B3, illustrative bar layouts)","Your wall reinforcement schedule or a documented literature mapping","OPEN"],
             ["FVD capacity, stroke, temperature, fatigue","Not checked; theoretical Cd","Catalogue or test data, or literature limits","OPEN"],
             ["FVD sign-off","Assumed verified by chat instruction in scratch copy only","Named reviewer and signed file","OPEN"],
             ["FVD 0-10 s failure cause","20 FVD elements went non-finite at about 2.5 s","Single-damper reproduction, smaller dt, reduced Cd sensitivity","OPEN"],
             ["Production gate","approved_for_nltha and project_material_calibration unmet","Human decision and project calibration","OPEN"],
             ["Native ETABS equivalence (44 wall-mesh points, 768 kN residual)","NOT_VERIFIED","Saved ETABS results","OPEN"],
             ["X-only first-step wall failure","Not retested: the 'X-only' rerun used diagnostic_excitation XY (both components)","Run with diagnostic_excitation X","OPEN"],
             ["First-mode period used for Cd (2.4012 s) vs nonlinear model (2.0055 s baseline, 2.0388 s with FVD)","Cd is period-independent; zeta_max overstated 2.5-3x (2.2-3.7 % not 7.6-8.8 %)","Choose: keep Cd and quote the lower zeta_max, or rerun with matched core EI","OPEN"],
             ["Brace fy 345 MPa, b 0.01","345 = ASTM A500 Gr C rectangular nominal minimum; not an IS 4923 grade (310/355); b has no source","Confirm project steel grade; use fy 310/345/355 and b 0.003/0.01/0.02 as sensitivity","OPEN"]]
    (out/"REVIEW_INDEX.json").write_text(json.dumps(dict(generated=D, status="ALL PENDING; exploratory only", items=index, fvd_devices=[dict(zip(dcols, r)) for r in dev_rows],
        run_results=[dict(zip(["event","run","orientations","status","note"], r)) for r in runs], open_items=[dict(zip(["item","state","needed","status"], r)) for r in openi], figures=[f"visuals/{f}" for f in figs]), indent=1, ensure_ascii=False), encoding="utf-8")
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    wb = openpyxl.Workbook()
    def sheet(name, header, data, widths=None, linkcol=None):
        ws = wb.create_sheet(name); ws.append(header)
        for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="305496")
        for d in data:
            ws.append(d)
            if linkcol is not None and d[linkcol]:
                c = ws.cell(row=ws.max_row, column=linkcol+1); c.hyperlink = d[linkcol]; c.font = Font(color="0563C1", underline="single")
        for i, h in enumerate(header, 1): ws.column_dimensions[L(i)].width = (widths or {}).get(h, 34 if len(h) > 6 else 14)
        for row in ws.iter_rows(min_row=2):
            for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions; return ws
    wb.remove(wb.active)
    sheet("Review index", cols, [[r.get(c) for c in cols] for r in index], {"id": 6, "group": 12, "sha256_16": 18, "decision": 11}, linkcol=cols.index("file"))
    sheet("FVD devices", dcols, dev_rows, {"citation": 40, "status": 40})
    sheet("Run results", ["event","run","orientations","status","note"], runs, {"note": 55})
    sheet("Open items", ["item","state","needed","status"], openi, {"item": 40, "state": 50, "needed": 50})
    ws = wb.create_sheet("Figures"); ws.append(["figure", "link"])
    for f in figs:
        ws.append([f, f"visuals/{f}"]); ws.cell(row=ws.max_row, column=2).hyperlink = f"visuals/{f}"
    ws.column_dimensions["A"].width = 44; ws.column_dimensions["B"].width = 44
    try:
        from openpyxl.drawing.image import Image
        for i, f in enumerate(figs):
            im = Image(str(out/"visuals"/f)); im.width, im.height = im.width*0.35, im.height*0.35; ws.add_image(im, f"D{2+i*17}")
    except Exception: pass
    wb.save(out/"REVIEW_INDEX.xlsx")
    import csv as _csv
    (out/"tables").mkdir()
    for ws in wb.worksheets:
        if ws.title == "Figures": continue
        with open(out/"tables"/(ws.title.replace(" ", "_")+".csv"), "w", newline="", encoding="utf-8-sig") as fh:
            _csv.writer(fh).writerows([[("" if c is None else c) for c in row] for row in ws.iter_rows(values_only=True)])
    import docx
    from docx.shared import Inches
    d = docx.Document(); d.add_heading("Items to be reviewed", 0)
    d.add_paragraph(f"Generated {D}. All results are EXPLORATORY; nothing here is engineering acceptance. Every decision is PENDING. Files are in the numbered folders; figures are in visuals/.")
    d.add_heading("Open items", 1)
    t = d.add_table(rows=1, cols=4); t.style = "Light Grid Accent 1"
    for c, h in zip(t.rows[0].cells, ["Item", "State", "Needed", "Status"]): c.text = h
    for r in openi:
        cells = t.add_row().cells
        for c, x in zip(cells, r): c.text = x
    d.add_heading("Figures", 1)
    for f in figs: d.add_paragraph(f); d.add_picture(str(out/"visuals"/f), width=Inches(6.2))
    d.add_heading("Items", 1)
    for r in index:
        d.add_heading(f'{r["id"]}  {r["name"]}', 2)
        if r.get("file"): d.add_paragraph("File: " + r["file"] + "  (sha256 " + r["sha256_16"] + ")")
        for k, lab in [("what","What"),("how","How obtained"),("where","Where from"),("when","When"),("why","Why"),("whose","Whose"),("values","Values"),("check","Review points")]:
            p = d.add_paragraph(); p.add_run(lab + ": ").bold = True; p.add_run(r.get(k) or "")
        p = d.add_paragraph(); p.add_run("Decision: PENDING    Comment: ").bold = True
    d.save(out/"REVIEW_INDEX.docx")
    import html
    def tr(cells): return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    h = ["<!doctype html><meta charset=utf-8><title>To be reviewed</title><style>body{font:14px system-ui;margin:2em;max-width:1200px}table{border-collapse:collapse;margin:1em 0}td,th{border:1px solid #bbb;padding:4px 8px;vertical-align:top}th{background:#305496;color:#fff}img{max-width:560px;margin:6px}.warn{background:#fff3cd;padding:8px}</style>",
         "<h1>To be reviewed</h1><p class=warn>Exploratory only. Every decision is PENDING. Nothing is engineering acceptance.</p><h2>Open items</h2><table><tr><th>Item<th>State<th>Needed<th>Status</tr>" + "".join(tr([html.escape(x) for x in r]) for r in openi) + "</table>",
         "<h2>Figures</h2>" + "".join(f'<a href="visuals/{f}"><img src="visuals/{f}" alt="{f}"></a>' for f in figs),
         "<h2>Files</h2><table><tr><th>ID<th>Folder<th>Name<th>File<th>What<th>Source<th>Values<th>Review points</tr>" +
         "".join(tr([r["id"], r["folder"], html.escape(r["name"]), (f'<a href="{r["file"]}">{html.escape(r["file"].split("/")[1])}</a>' if r.get("file") else "MISSING"), html.escape(r["what"]), html.escape(r["where"]), html.escape(r["values"]), html.escape(r["check"])]) for r in index) + "</table>",
         "<h2>Run results</h2><table><tr><th>Event<th>Run<th>Orientations<th>Status<th>Note</tr>" + "".join(tr([html.escape(x) for x in r]) for r in runs) + "</table>"]
    (out/"index.html").write_text("\n".join(h), encoding="utf-8")
    (out/"README.md").write_text("# TO_BE_REVIEWED\n\nOpen `index.html` (visual dashboard), `REVIEW_INDEX.xlsx` (sheets: Review index with hyperlinks, FVD devices, Run results, Open items, Figures; generated, NOT tracked in git because repo policy keeps workbooks under excel/; regenerate with the builder) and `tables/*.csv` (the same sheets as tracked CSV that Excel opens), `REVIEW_INDEX.docx` (with figures) or `REVIEW_INDEX.json`.\n\nFolders: " + ", ".join(sorted(set(FOLDERS.values()))) + ", visuals/. Fill Decision and Comment; nothing is approved on anyone's behalf.\n\nBack to the [NLTHA workflow hub](../docs/00_NLTHA_WORKFLOW_HUB.md). Builder: [guide](../docs/validation/20261211_REVIEW_PACKAGE.md).\n", encoding="utf-8")
    print(len(index), "rows;", sum(1 for r in index if not r.get("file")), "missing;", len(figs), "figures")

if __name__ == "__main__": main()
