"""Signed first-order equivalent static support split. Run python -B static_sharing.py [outputs].

For each fixed eccentricity and axis, subtract the negative earthquake combination
from its positive companion and divide by two. The D + 0.3 L contribution then
cancels. Reverse support reactions to express action on the supports. Derive E0
as the mean of the two eccentricity increments, separately verifying torque.
This is a linear diagnostic only. It is neither MRSM nor a second-order envelope.
The ESM comparison does not establish ESM applicability for a high-rise.

Sum signed actions from 18 column and 14 wall supports. Retain x=12, y=9 m as
the moment reference. About Y for a +X load, take My - (x-12) Fz. About -X
for a +Y load, take -Mx - (y-9) Fz. Each family therefore includes foundation
level bending and axial couples, and does not imply member utilization.
"""
from sharing import CHANNELS, OUT, SUPPORTS, np, Path, read_model, read_table, require, write_csv
import json
import sys


def reactions(model, state, axis, ecc, sha):
    pair = []
    for label, sign in [("POS",1), ("NEG",-1)]:
        name = f"ESM_{state}_E_{axis}_{label}_PARALLEL_{axis}{ecc}"
        file, = (model / f"03_ESM/RUNS/LINEAR_FOUNDATION_{state}" / name).rglob(name+".csv")
        meta = json.loads(file.with_suffix(".json").read_bytes())
        require(meta["model_sha256"] == sha and meta["method"] == "ESM" and
                meta["state"] == state and meta["case"] == name and
                meta["load_pattern_factors"] == {"Floor Finish":1,"Live":.3,"Partition":1,
                                                "Self Weight":1,"Wall":1} and
                meta[f"{axis}_eccentricity"] == ecc and
                (meta["Ex_factor"],meta["Ey_factor"]) == ((sign,0) if axis == "X" else (0,sign)),
                file)
        records = read_table(file)
        require([r["support_tag"] for r in records] == list(map(str,SUPPORTS))+["GLOBAL_RESULTANT"]
                and all(r["combination"] == name for r in records), file)
        pair.append(np.array([[float(r[k]) for k in CHANNELS] for r in records]))
    return (pair[1]-pair[0])/2


def evaluate(root, layout, width):
    base = root / f"Level{width}"
    model = base / f"U{width}" / layout
    w, = (r for r in read_table(base/"Build/Weights.csv") if r["layout"] == layout)
    sha = w["model_sha256"]
    read_model(model,sha)
    data = json.loads((model/"OpenSees_Complete_Model_Data_V118.json").read_bytes())
    tags = {n for f in data["frames"] if f["category"] == "COLUMN" for n in f["nodes"]}
    col = np.array([n in tags for n in SUPPORTS])
    xyz = np.array([data["nodes"][str(n)] for n in SUPPORTS])
    offset = np.array([12.,9.,0.])
    require(col.sum() == 18 and (xyz[:,2] == 0).all(), model)
    for state in ("ULS","SLS"):
        results, = (model / "05_MRSM/RUNS" / state).rglob("MRSM_Results_V132.json")
        mrsm = json.loads(results.read_bytes())
        for axis, i in [("X",0),("Y",1)]:
            plus, minus = [reactions(model,state,axis,e,sha) for e in ("Eplus","Eminus")]
            for ecc, values in [("E0",(plus+minus)/2),("Eplus",plus),("Eminus",minus)]:
                case = axis+"_"+ecc
                ref = mrsm[case]
                require(ref["model_sha256"] == sha, sha)
                F, M = values[:-1,:3], values[:-1,3:]
                fixed = values[-1]
                np.testing.assert_allclose(F.sum(0),fixed[:3],atol=1e-6)
                np.testing.assert_allclose((M+np.cross(xyz,F)).sum(0),fixed[3:],atol=1e-5)
                V = F[:,i].sum()
                nominal = float(ref["reference_ESM_base_shear_kN"])
                np.testing.assert_allclose(V,nominal,rtol=1e-7)
                lever = np.cross(xyz-offset,F)
                j, orientation = (1,1) if axis=="X" else (0,-1)
                axial = orientation*lever[:,j]
                bend = orientation*M[:,j]
                OT = (axial+bend).sum()
                torque = (M[:,2]+lever[:,2]).sum()
                expected_ecc = {"E0":0,"Eplus":1,"Eminus":-1}[ecc] * (-.9 if axis=="X" else 1.8)
                np.testing.assert_allclose(torque/V,expected_ecc,atol=1e-7)
                require(OT > 0 and V > 0, case)
                yield dict(width_mm=width,layout=layout,state=state,case=case,
                           source="mean of Eplus and Eminus" if ecc=="E0" else "signed pair",
                           shear_kN=V, column_kN=F[col,i].sum(),wall_kN=F[~col,i].sum(),
                           column_pct=100*F[col,i].sum()/V,wall_pct=100*F[~col,i].sum()/V,
                           OT_kNm=OT,column_OT_pct=100*(axial+bend)[col].sum()/OT,
                           wall_OT_pct=100*(axial+bend)[~col].sum()/OT,
                           column_axial_kNm=axial[col].sum(),column_bend_kNm=bend[col].sum(),
                           wall_axial_kNm=axial[~col].sum(),wall_bend_kNm=bend[~col].sum(),
                           Mz_kNm=torque,shear_minus_reference_kN=V-nominal,model_sha256=sha)


def main(root):
    rows = [r for n in (0,1,3,5) for width in (800,750) for r in evaluate(root,f"M{n}",width)]
    require(len(rows) == 96, "coverage")
    write_csv("StaticSharing.csv",rows)
    print("Max absolute residual kN",max(abs(r["shear_minus_reference_kN"]) for r in rows))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else OUT.parent)
