"""Current net M45/CHS20 domain, with tangent-consistent modal frame forces.
[REF docs/validation/NET20_406.md]
"""
import ast
import json
import re
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from components.model import portable_linear
from components.nbc105 import chs406, chs457, chs457_walls
from components.nbc105.p28_linear import require, rows, save, sha256_file


def _upgrade(text, expected_count):
    require(all(x not in text for x in ("-jntOffset", "-consistent", "ops.eleLoad")), "unsupported tangent")
    tags = {int(t) for t in re.findall(r"ops\.geomTransf\('Linear' if first else 'PDelta', (\d+),", text)}
    require(len(tags) == expected_count, "incomplete PDelta frame set")
    for line in text.splitlines():
        if line.startswith("    ops.element('elasticBeamColumn',"):
            args = ast.literal_eval(line.strip()[len("ops.element"):])
            if args[1] in tags:
                require(args[10] == args[1], "mismatched PDelta transform")
    template = Path(portable_linear.__file__).read_text(encoding="utf8")
    start = text.index("def _spectrum(")
    text = text[:start] + "\nPDELTA_TAGS = set(" + repr(sorted(tags)) + ")\n"
    text += template[template.index("def _preload_frames"):template.index("def run_standalone")]
    return text


def domain(root, study, name):
    """Use only the matched CHS20 trial. Old assembly supplies topology, never actions or bars. [REF docs/validation/NET20_406.md]"""
    require(study.name == chs406.NET20, "current 20 mm study required")
    folder = study / "Run" / name
    _, sha = chs457_walls._identity(folder, name, net45=True)
    spec = chs406.plan(root, name, study=study)
    trial = json.loads((folder / "Trial.json").read_bytes())
    report = json.loads((folder / "complete.json").read_bytes())
    require(all(trial[k] == v for k,v in json.loads(json.dumps(spec)).items()), "different trial")
    source = root / "OpenSees_Python" / chs457.EXPORT / (name + ".py")
    require(sha256_file(source) == chs457.SOURCE[name], "frozen assembly changed")
    text = chs457.mv.rewrite(source.read_text(encoding="utf-8-sig"), spec)
    text = _upgrade(text, 3750 + chs457.LEGS[name])
    template = Path(portable_linear.__file__).read_text(encoding="utf8")
    text += "INPUT = " + repr(report["inputs"]) + "\n"
    text += "MODEL.update(model_sha256=" + repr(sha) + ", trial='NET20_406', section_mm=[406.4,20.0])\n"
    frozen = source.read_text(encoding="utf-8-sig")
    text += template[template.index("def run_standalone"):] + "\n" + frozen[frozen.index('if __name__ == "__main__":'):]
    return text, report, sha


def recover(root, study, name):
    """Replay the full linear domain. Store only changed frame responses. [REF docs/validation/NET20_406.md]"""
    text, report, sha = domain(root, study, name)
    out = study / "Frame20" / name
    out.mkdir(parents=True, exist_ok=True)
    script = out / (name+".py")
    script.write_text(text, encoding="utf8", newline="\n")
    require(text.count("    tags = ops.getEleTags()\n    supports = MODEL") == 1, "unexpected frame reader")
    text = text.replace("    tags = ops.getEleTags()\n    supports = MODEL",
                        "    tags = sorted(PDELTA_TAGS)\n    supports = MODEL")
    ns = {"__name__":"_linear_replay", "__file__":str(script)}
    exec(compile(text, str(script), "exec"),ns)  # noqa: S102 - pinned source
    checks = []
    with threadpool_limits(limits=1):
        for state in ("uls","sls"):
            found = ns["_spectrum"](out, state, report[state]["reference"])
            fn = state + "_modes.csv"
            t0,t1 = [np.loadtxt(f/fn,delimiter=",")[:,0] for f in (study/"Run"/name,out)]
            require(len(t1)==40 and np.allclose(t0,t1,rtol=1e-6,atol=1e-9), "mode change")
            for key,item in found.items():
                case = state+"_"+key
                ref = report[state]["mrsm"][key]
                for field in ("raw_kN","scaled_kN","mass_pct","scale","drift"):
                    require(np.isclose(ref[field],item[field],rtol=1e-5,atol=1e-8), "changed "+field)
                checks.append(dict(layout=name, case=case, trial=sha, script=sha256_file(script),
                                   frames=len(ns["PDELTA_TAGS"]), scaled_kN=ref["scaled_kN"],
                                   support_kN=item["support_kN"], period_error_s=max(abs(t0-t1)),
                                   file=sha256_file(out/(case+"_elements.npz")),
                                   reactions=sha256_file(out/(case+"_supports.csv"))))
    require(len(checks)==12, "incomplete spectra")
    save(out/"Audit.csv",checks)


def read(study, name, key, trial, ids):
    """Read matching modal member end actions. [REF docs/source/components/nbc105/net20_frames.py.md]"""
    folder = study / "Frame20" / name
    [row] = (r for r in rows(folder/"Audit.csv") if r["case"] == key)
    path = folder / (key+"_elements.npz")
    require(row["trial"] == trial and row["layout"] == name and row["file"] == sha256_file(path),
            "wrong modal frame source")
    with np.load(path,allow_pickle=False) as data:
        tags = data["tags"]
        require(np.all(data["sizes"]==12) and np.array_equal(np.sort(ids),tags), "frame mismatch")
        return data["global_end_forces"].reshape(-1,12)[np.searchsorted(tags,ids)]



def audit(study):
    """Reject stale caller, cross-layout or unbalanced reactions before publication. [REF docs/validation/NET20_406.md]"""
    from components.nbc105 import chs457_forces as f

    out, channels = [], []
    for row in rows(study / "Forces/Layouts.csv"):
        name = row["layout"]
        folder = study / "Frame20" / name
        tangent = study / "Tangent20" / name
        script = sha256_file(folder / (name+".py"))
        design = f.schedule(study.parent / "geometry", study, name)
        require(sha256_file(design) == row["reinforcement"]
                and sha256_file(folder/"Audit.csv") == row["frame_receipt"], "stale layout " + name)
        expected = {s+"_"+a+"_"+e for s in ("uls","sls") for a in "XY" for e in ("E0","Eplus","Eminus")}
        cases = {r["case"]:r for r in rows(tangent/"Audit.csv")}
        require(cases.keys()==expected,"secondary reaction audit")
        for r in rows(folder/"Audit.csv"):
            case = r["case"]
            expected.remove(case)
            ref = cases[case]
            require(r["trial"] == ref["trial"] == row["trial"] and r["script"] == script
                    and ref["equilibrium"]=="MATCH" and r["layout"]==ref["layout"]==name
                    and int(r["frames"]) == 3750 + int(row["steel"]), "unverified modal base")
            fn = case + "_supports.csv"
            require(sha256_file(folder/(case+"_elements.npz"))==r["file"]
                    and sha256_file(folder/fn)==r["reactions"] and sha256_file(tangent/fn)==ref["file"],
                    "changed envelope")
            a,b = [np.loadtxt(path/fn,delimiter=",") for path in (folder,tangent)]
            require(a.shape==b.shape==(32,7) and len(set(a[:,0]))==32
                    and np.allclose(a,b,rtol=1e-8,atol=1e-5)
                    and np.isclose(float(r["support_kN"]),float(ref["scaled_kN"]),rtol=1e-4),
                    "independent support mismatch")
            out.append(dict(**ref,frames=r["frames"],source=design.parent.name,
                            max_component_difference=float(abs(a-b).max())))
            channels.extend(dict(layout=name,case=case,node=int(v[0]),
                                 **dict(zip(("Fx_kN","Fy_kN","Fz_kN","Mx_kNm","My_kNm","Mz_kNm"),v[1:])))
                            for v in a)
        require(not expected,"missing production spectra")
    require(len(out)==84 and len(channels)==2688,"incomplete reaction coverage")
    save(study/"Balance/Audit.csv",out)
    save(study/"Balance/Supports.csv",channels)
    return out


if __name__ == "__main__":
    recover(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
