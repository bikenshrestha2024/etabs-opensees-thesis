"""In-building sensitivity of the spandrel (coupling-beam) model: shell mesh size versus the TBI beam.

Usage: python lintel-option-sensitivity.py <scratch_dir> <export_folder_name> <SHELL|TBI|TBI_GROSS> [link_factor]
Builds the export elastic and unloaded (ULS), applies NBC 105:2025 ESM X and Y (same storey forces for every variant)
and reports roof drift, the first periods and the shear of every lintel under ESM X:
  SHELL: shell nodal forces of the lintel cells left of the mid-span line, summed over the nodes on that line;
  TBI / TBI_GROSS: the mid-span spring force (TBI_GROSS sets the TBI stiffness factors to 1, gross Timoshenko beam).
Writes <scratch_dir>/sens_<folder>_<variant>.json. Scratch diagnostic; no model change.
"""
import json, os, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
os.chdir(REPO)
SCR, FOLDER, VARIANT = Path(sys.argv[1]), sys.argv[2], sys.argv[3].upper()
FACTOR = sys.argv[4] if len(sys.argv) > 4 else ""
work = SCR / FOLDER
os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "" if VARIANT == "SHELL" else "TBI"

import numpy as np
import openseespy.opensees as ops
import components.model.lintel_beam_hinge as LBH
from components.sections import coupling_beam_hinge as H
from components.model.assembly import build_complete_model
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.shared.eigen_solver import solve_eigen
from components.validation import coupled_wall as CW

if FACTOR:
    LBH.RIGID_LINK_SECTION_FACTOR = float(FACTOR)
if VARIANT == "TBI_GROSS":
    H.stiffness_factors = lambda ratio, basis: (1.0, None)  # gross EI and 5/6 G A
T0 = time.time()
# Lintel geometry from the historical (2x1) export: object ids, axis and mid-span are mesh independent.
ref = json.loads((SCR / "V156_copy" / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
plan = lintel_beam_hinge_plan(ref, "TBI", with_demand=False)
data = json.loads((work / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
emap_file = SCR / f"emap_sens_{FOLDER}_{VARIANT}.json"
built = build_complete_model(work, mode="elastic", preload=False, limit_state="ULS", element_map_output=emap_file)
emap = json.loads(emap_file.read_text())
out = dict(folder=FOLDER, variant=VARIANT, link_factor=LBH.RIGID_LINK_SECTION_FACTOR if VARIANT != "SHELL" else None,
           nodes=len(ops.getNodeTags()), elements=len(ops.getEleTags()))
CW._static_setup(ops)
try:
    lam = solve_eigen(ops, 3)
    out["periods_s"] = [float(2 * np.pi / np.sqrt(v)) for v in lam]
except Exception as exc:  # noqa: BLE001
    out["periods_s"] = str(exc)
cfg = CW.spectrum_config(dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2,
                              damping=0.05, T1_X=2.0386, T1_Y=1.702))
for tag in ops.getPatterns():
    ops.remove("loadPattern", tag)
masters = sorted((g["master_xyz"][2], int(g["master_tag"])) for g in data["diaphragms"])
for axis, d in (("X", 0), ("Y", 1)):
    esm, forces = CW.esm_forces(work, cfg, axis)
    CW._static_setup(ops)
    CW._solve_pattern(ops, 9100 + d, [(n, [f if i == d else 0.0 for i in range(6)]) for n, f in forces])
    u = [ops.nodeDisp(m, d + 1) for _, m in masters]
    out[f"roof_{axis}_mm"] = 1e3 * u[-1]
    shears = {}
    for oid, r in plan.items():
        ax, smid = r["axis"], 0.5 * (r["s_left"] + r["s_right"])
        if VARIANT == "SHELL":
            v = 0.0
            for t in emap.get("AREA:" + oid, ()):
                nodes = ops.eleNodes(t)
                xs = [ops.nodeCoord(n)[ax] for n in nodes]
                if sum(xs) / len(xs) >= smid:
                    continue
                f = ops.eleForce(t)
                v += sum(f[6 * i + 2] for i, x in enumerate(xs) if abs(x - smid) < 1e-6)
            shears[oid] = abs(v)
        else:
            shears[oid] = abs(ops.eleResponse(built["lintel_hinge_tags"][oid], "force")[2])
    out[f"lintel_shear_{axis}_kN"] = shears
    CW._clear_pattern(ops, 9100 + d)
out["seconds"] = time.time() - T0
(SCR / f"sens_{FOLDER}_{VARIANT}{'_f' + FACTOR if FACTOR else ''}.json").write_text(json.dumps(out, indent=1))
print("SENS", FOLDER, VARIANT, FACTOR, "T", out["periods_s"] if isinstance(out["periods_s"], str) else
      [round(x, 3) for x in out["periods_s"]], "roofX %.1f roofY %.1f" % (out["roof_X_mm"], out["roof_Y_mm"]),
      "lintel X sum %.0f" % sum(out["lintel_shear_X_kN"].values()), "s %.0f" % out["seconds"])
