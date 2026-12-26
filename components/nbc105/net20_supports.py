"""Recover signed support actions before CQC, with equilibrium and replay checks.
[REF docs/validation/NET20_406.md]
"""
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from components.nbc105.p28_linear import require, save, sha256_file


def correct(source):
    """Repair the preload subtraction in pinned linear exports in memory. [REF docs/validation/NET20_406.md]"""
    old = "for n in supports])-gravity)*sign"
    start = "    baseline = forces()"
    require(source.count(start) == source.count(old) == 1, "unknown modal baseline")
    return source.replace(start, start + """
    ops.reactions()
    zero_reactions = np.array([ops.nodeReaction(n) for n in supports])""").replace(
        old, "for n in supports])-zero_reactions)*sign"
    )


def resultant(actions, positions, origin):
    """Translate the support moments in each signed mode before summing. [REF docs/validation/NET20_406.md]"""
    values = np.asarray(actions, dtype=float).copy()
    values[..., 3:] += np.cross(np.asarray(positions) - origin, values[..., :3])
    return values.sum(axis=1)


def check_ends(ops, supports, tags, sizes, modal, reactions):
    """Check signed support reactions against connected member ends before combination. [REF docs/source/components/nbc105/net20_supports.py.md]"""
    offsets = {node: i for i, node in enumerate(supports)}
    ends = np.zeros_like(reactions)
    for tag, start, width in zip(tags, np.cumsum(sizes) - sizes, sizes):
        nodes = ops.eleNodes(tag)
        require(len(nodes)*6 == width, "unexpected support DOFs")
        for i, node in enumerate(nodes):
            if node in offsets:
                ends[:, offsets[node]] += modal[:, start+6*i:start+6*i+6]
    error = float(np.max(abs(ends-reactions)))
    require(np.allclose(ends, reactions, rtol=1e-7, atol=1e-5), f"reaction discrepancy {error}")
    return error


def replay(root, study, name, *, tangent=False):
    """Recompute only spectra, using the same domains and 40 modes per profile. [REF docs/validation/NET20_406.md]"""
    from components.nbc105 import chs406, chs457, chs457_walls as walls
    spec = chs406.plan(root, name, study=study)
    folder = study / "Run" / name
    _, sha = walls._identity(folder, name, net45=True)
    require(json.loads((folder / "Trial.json").read_bytes())["wall_trial"] == spec["wall_trial"], "wall card")
    report = json.loads((folder / "complete.json").read_bytes())
    target = study / ("Tangent20" if tangent else "Supports20") / name
    target.mkdir(exist_ok=False, parents=True)
    source = root / "OpenSees_Python" / chs457.EXPORT / (name + ".py")
    require(sha256_file(source) == chs457.SOURCE[name], "source drift")
    text = chs457.mv.rewrite(source.read_text(encoding="utf-8-sig"), spec)
    # Only the elements connected to a support are needed for the nodal sum.
    text = text.replace("    baseline = forces()", """    fixed = set(supports)
    tags = [t for t in tags if fixed.intersection(ops.eleNodes(t))]
    baseline = forces()""")
    begin = text.index("            envelope = np.concatenate([cqc(modal")
    end = text.index("            print(state, key, results[key]", begin)
    text = text[:begin] + """            if not i and not ecc:
                rr = np.asarray([r[4] for r in rows])
                error = check_ends(ops, supports, tags, sizes, modal, rr)
                signed = resultant(rr, [ops.nodeCoord(n) for n in supports], [12.,9.,-5.5])
            results[key]["raft"] = scale*cqc(signed*gamma[:,None], rho)
            results[key]["error"] = error
""" + text[end:]
    ns = {"__name__": "_audit", "__file__": str(source), "check_ends": check_ends, "resultant": resultant}
    if tangent:
        from components.nbc105 import net20_tangent
        text, tags = net20_tangent.instrument(text)
        ns.update(tangent=net20_tangent, delta_tags=tags)
    exec(compile(text, str(source), "exec"), ns)  # noqa: S102 - pinned study
    ns["INPUT"] = report["inputs"]
    checks = []
    with threadpool_limits(limits=1):
        for state in ("uls", "sls"):
            found = ns["_spectrum"](target, state, report[state]["reference"])
            fn = state + "_modes.csv"
            t0, t1 = [np.loadtxt(f / fn, delimiter=",")[:, 0] for f in (folder, target)]
            require(len(t0)==40 and np.allclose(t0,t1,rtol=1e-6,atol=1e-9), "mode change")
            for key, item in found.items():
                ref = report[state]["mrsm"][key]
                for k in ("raw_kN", "scaled_kN", "mass_pct", "scale", "drift"):
                    require(np.isclose(ref[k],item[k],rtol=1e-5,atol=1e-8), "changed " + k)
                case = state + "_" + key
                path = target / (case + "_supports.csv")
                data = np.loadtxt(path,delimiter=",")
                require(data.shape==(32,7) and np.isfinite(data).all() and np.min(data[:,1:])>=0, "supports")
                base = item["raft"]["XY".index(key[0])]
                err = abs(base - ref["scaled_kN"])
                require(np.isfinite(base) and base>0, "invalid signed resultant")
                # Preserve the original equilibrium criterion. Failed checks are reported, never renormalized.
                equilibrium = "MATCH" if np.isclose(base,ref["scaled_kN"],rtol=1e-4) else "OPEN"
                checks.append(dict(layout=name,case=case,trial=sha,period_error_s=max(abs(t1-t0)),
                                   base_error_kN=err,base_error_pct=100*err/ref["scaled_kN"],equilibrium=equilibrium,end_error=item["error"],scaled_kN=ref["scaled_kN"],
                                   **dict(zip(("Fx","Fy","Fz","Mx","My","Mz"),item["raft"])),
                                   file=sha256_file(path)))
                if tangent:
                    checks[-1].update(unadjusted_kN=float(item["unadjusted"]),
                                      unadjusted_error_kN=abs(item["unadjusted"]-ref["scaled_kN"]))
    require(len(checks)==12, "case count")
    save(target / "Audit.csv", checks)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("layout")
    parser.add_argument("--tangent", action="store_true")
    args = parser.parse_args()
    replay(args.root.resolve(), args.study.resolve(), args.layout, tangent=args.tangent)
