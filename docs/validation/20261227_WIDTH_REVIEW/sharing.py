"""Compare the undamped-device layouts M0/M1/M3/M5 in the two corrected width archives.

Run python sharing.py [output_root]. The root contains Level750 and Level800.
No model generation, solver, design decision or change to the archived cases.

Each row uses the saved signed 40-mode BOTTOM cut immediately above the lower
level. For total vector T, correlation R and force scale s, the portion of
s sqrt(T'RT) attributed to a signed family f is s f'RT / sqrt(T'RT). This is
a projection on a given cut response, not a family peak, a simultaneous time
step or an extra code combination. No discarded signs or absolute-value sums.
Negative values and shares above 100 percent indicate opposing action.
OT is My for X and Mx for Y about the reference x=12, y=9 metres at cut z.
OT shares use their own signed OT total, not the time of peak shear.

components/shared/component_transfer.py builds the cut on vertical and
inclined elements. The wall path includes wall shells, extra vertical shell
patches and wall embedded constraint forces. No separate steel/concrete split.
Braces include conventional outrigger, belt and cap only where crossing the cut.
Shell slabs, beams and explicit coupling beams redistribute the loads via
their joints. They do not directly cross these horizontal cuts.

Sharing.csv contains base rows, including independent scaled CQC recovery
from 32-support modal resultant and inertia. StoreySharing.csv contains all
25 levels. Family values are taken at sections, not inferred from unsigned
per-node reaction envelopes. Cut/reaction residuals are reported as recorded.
The modal signed cut vectors and total support vectors are different exports.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np

OUT = Path(__file__).resolve().parent
SUPPORTS = [1,2,3,4,5,6,7,8,13,14,23,24,25,26,35,36,41,42,51,52,53,54,63,64,69,70,71,72,73,74,75,76]
WALL = ["SHEAR WALL", "SHELLMITC4", "ASDEMBEDDEDNODEELEMENT"]
STEEL = ["CONVENTIONAL OUTRIGGER", "BELT TRUSS", "CAP TRUSS"]
CASES = [a + "_" + e for a in "XY" for e in ("E0","Eplus","Eminus")]
CHANNELS = ["Fx_kN","Fy_kN","Fz_kN","Mx_kNm","My_kNm","Mz_kNm"]


def require(condition, context):
    if not condition:
        raise ValueError(context)


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_model(folder, sha):
    raw = (folder / "OpenSees_Complete_Model_Data_V118.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sha, folder)
    model = json.loads(raw)
    def base_tags(group, category):
        return {n for e in model[group] if e["category"] == category
                for n in e["nodes"] if model["nodes"][str(n)][2] == 0}
    cols = base_tags("frames", "COLUMN")
    walls = base_tags("shells", "SHEAR WALL")
    require(len(cols) == 18 and cols < set(SUPPORTS) and not cols & walls
            and set(SUPPORTS) - cols <= walls, folder)


def project(parts, total, rho, scale):
    # Apply the same directional projection to every family. Do not rescale to close.
    ref = rho @ total
    denominator = total @ ref
    require(denominator > 0, "Zero or invalid CQC reference")
    size = scale * np.sqrt(denominator)
    fractions = parts @ ref / denominator
    require(abs(fractions.sum() - 1) < 1e-8, "Family closure")
    return size, fractions * 100


def evaluate(folder, width, layout, state, name, case, sha):
    prefix = state + "_" + name
    def src(suffix):
        return folder / (prefix + "_" + suffix)
    metadata = dict(method="MRSM", response_case=name, limit_state=state,
                    basis="CQC_ENVELOPE_SCALED_NBC_7_5")
    index = json.loads(src("Component_Transfer_Index.json").read_bytes())
    require(index["model_sha256"] == case["model_sha256"] == sha and
            case["support_case"] == "PHYSICAL_32" and
            case["support_case_evidence"]["actual_supports"] == 32 and
            case["modal_support_recovery"] == "GRAVITY_TANGENT" and
            case["seismic_mass_policy"] == "SOURCE_DISTRIBUTED" and
            case["gravity_profile"] == "SEISMIC_SOURCE" and
            case["axis"] == name[0] and case["limit_state"] == state and
            all(index[key] == val for key, val in metadata.items()), prefix)
    table = index["tables"]["storey_family"]
    actions = read_table(src("Storey_Family_Actions.csv"))
    require(len(actions) == table["rows"] and table["channels"] == CHANNELS and
            all(all(r[k] == v for k,v in metadata.items()) for r in actions), prefix)
    rx = read_table(src("Support_Reactions_V132.csv"))
    require([int(r["node_tag"]) for r in rx] == SUPPORTS, "Support order " + prefix)
    modal = read_table(src("Modal_Force_Equilibrium_V132.csv"))
    for rows in (modal, case["modal_rows"]):
        require([int(r["mode"]) for r in rows] == list(range(1,41)), prefix)
    inertia = np.array([float(r["modal_inertia_base_shear_kN"]) for r in modal])
    support = -np.array([float(r["modal_support_reaction_kN"]) for r in modal])
    np.testing.assert_allclose(inertia, case["modal_base_shears_kN"], atol=1e-9)
    with np.load(src("Modal_Component_Values.npz"), allow_pickle=False) as npz:
        omega, rho = npz["omega_rad_s"], npz["cqc_correlation"]
        scale = npz["force_scale"].item()
        signed = npz["storey_family"]
    require(scale == case["force_scale"] and signed.shape == (40,len(actions),6)
            and np.isfinite(signed).all(), prefix)
    np.testing.assert_allclose(omega,[r["omega_rad_s"] for r in case["modal_rows"]],rtol=1e-10)
    ratio = omega[None,:] / omega[:,None]
    expected = .02*(1+ratio)*ratio**1.5 / ((1-ratio**2)**2+.01*ratio*(1+ratio)**2)
    np.testing.assert_allclose(rho, expected, rtol=1e-10)
    # The NPZ contains no family labels. Verify every CSV row and channel against it.
    flat = signed.reshape(40,-1)
    reconstructed = scale * np.sqrt(np.maximum(0, ((rho @ flat)*flat).sum(axis=0)))
    reported = np.array([[float(r[c]) for c in CHANNELS] for r in actions])
    np.testing.assert_allclose(reconstructed.reshape(-1,6), reported, rtol=1e-6, atol=1e-7)
    def norm(v):
        return scale * np.sqrt(v @ rho @ v)
    Vs, Vi = norm(support), norm(inertia)
    np.testing.assert_allclose([Vs,Vi],[case["scaled_support_base_shear_kN"],
                                        case["scaled_modal_base_shear_kN"]],rtol=1e-8)
    frame = {"M0":0,"M1":1,"M3":2,"M5":3}[layout]
    families = set(WALL + STEEL[:frame] + ["COLUMN","TOTAL","APPLIED_ABOVE"])
    bottom = {}
    for i, r in enumerate(actions):
        if r["cut"] != "BOTTOM":
            continue
        key = int(r["storey"]), r["family"]
        require(key not in bottom and key[1] in families and float(r["x_ref_m"]) == 12
                and float(r["y_ref_m"]) == 9, (prefix,key))
        bottom[key] = i
    require({f for _,f in bottom} == families and {s for s,_ in bottom} == set(range(1,26)), prefix)
    shear, ot = (0,4) if name[0] == "X" else (1,3)
    for level in range(1,26):
        rows = {f:i for (s,f),i in bottom.items() if s == level}
        require(set(WALL + ["COLUMN","TOTAL","APPLIED_ABOVE"]) <= rows.keys(), (level,rows))
        if level == 1:
            require(not rows.keys() & set(STEEL) and int(actions[rows["COLUMN"]]["elements"]) == 18,
                    "Unexpected base family")
        total = signed[:,rows["TOTAL"],:]
        col = signed[:,rows["COLUMN"],:]
        wall = signed[:,[rows[f] for f in WALL],:].sum(axis=1)
        brace = signed[:,[rows[f] for f in STEEL if f in rows],:].sum(axis=1)
        parts = np.stack([col,wall,brace])
        np.testing.assert_allclose(parts.sum(axis=0),total,rtol=1e-9,atol=1e-6)
        V,sh = project(parts[:,:,shear],total[:,shear],rho,scale)
        M,mo = project(parts[:,:,ot],total[:,ot],rho,scale)
        data = dict(width_mm=width, layout=layout, state=state, case=name, storey=level,
                    cut_z_m=float(actions[rows["TOTAL"]]["z_m"]), shear_kN=V,
                    column_pct=sh[0], wall_path_pct=sh[1], brace_pct=sh[2],
                    OT_kNm=M, column_OT_pct=mo[0], wall_path_OT_pct=mo[1], brace_OT_pct=mo[2])
        base = None
        if level == 1:
            base = dict(data, column_kN=V*sh[0]/100, wall_path_kN=V*sh[1]/100,
                        support_kN=Vs, inertia_kN=Vi, cut_minus_support_kN=V-Vs,
                        cut_minus_support_pct=(V/Vs-1)*100, support_minus_inertia_pct=(Vs/Vi-1)*100,
                        peak_mode_cut_minus_support_unscaled_abs_kN=max(abs(total[:,shear]-support)),
                        model_sha256=sha)
        yield data, base


def write_csv(filename, values):
    with (OUT / filename).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=values[0].keys())
        writer.writeheader()
        for r in values:
            writer.writerow({k:format(v,".12g") if isinstance(v,float) else v for k,v in r.items()})


def main(root):
    bases, cuts = [], []
    for layout in ("M0","M1","M3","M5"):
        for width in (800,750):
            series = root / f"Level{width}"
            weights = read_table(series / "Build/Weights.csv")
            require([r["layout"] for r in weights] == [f"M{i}" for i in range(7)], series)
            sha = weights[int(layout[1])]["model_sha256"]
            model = series / f"U{width}" / layout
            read_model(model, sha)
            for state in ("ULS","SLS"):
                file, = (model / "05_MRSM/RUNS" / state).rglob("MRSM_Results_V132.json")
                results = json.loads(file.read_bytes())
                require(set(results) == set(CASES), file)
                for name in CASES:
                    for row, base in evaluate(file.parent,width,layout,state,name,results[name],sha):
                        cuts.append(row)
                        if base:
                            bases.append(base)
            print(layout,width,"checked")
    require(len(bases) == 96 and len(cuts) == 2400, "Coverage")
    write_csv("Sharing.csv", bases)
    write_csv("StoreySharing.csv", cuts)
    for field in ("cut_minus_support_pct", "support_minus_inertia_pct"):
        print(field, "max absolute", max(abs(r[field]) for r in bases))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else OUT.parent)
