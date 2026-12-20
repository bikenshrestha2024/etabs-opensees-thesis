"""Repeat the M6 east storey 16 YX cut and locate the post-commit free-force extremes."""

import argparse
import csv
import json
from pathlib import Path
import numpy as np
import m6_pier as pier
import m6_pier_dynamic as dyn


def trace(h, study, d, dt, dest):
    api = h.ops
    tags = {
        t: (ns, str(r["object"]))
        for r in d.panels
        for ns in [tuple(r["nodes"])]
        for t in [d.tags[ns]]
    }

    class Probe:
        def __getattr__(self, key):
            return getattr(api, key)

        def reactions(self, *args):
            api.reactions(*args)
            t = api.getTime() - 1
            free = [
                (abs(v), n, j + 1, v)
                for n in d.xyz
                if n not in d.base
                for j, v in enumerate(api.nodeReaction(n)[:3])
                if n not in d.top or j == 2
            ]
            peak, node, dof, signed = max(free)
            if t < 1.65 and peak < 10:
                return
            attached = []
            for tag, (ns, source) in tags.items():
                if node not in ns:
                    continue
                f = api.eleForce(tag)[6 * ns.index(node) + dof - 1]
                attached.append((abs(f), tag, source, f))
            _, tag, source, f = max(attached)
            strain = api.eleResponse(tag, "strains")
            stress = api.eleResponse(tag, "stresses")
            if len(strain) != 32 or len(stress) != 32:
                raise ValueError("Missing panel response")
            row = [
                t,
                api.testIter(),
                api.testNorms()[api.testIter() - 1],
                node,
                dof,
                signed,
                tag,
                source,
                tag in confined,
                f,
                max(map(abs, strain)),
                max(map(abs, stress)),
                sum(r[-1] for r in attached),
            ]
            if not np.isfinite(np.array(row, float)).all():
                raise ValueError("Nonfinite values")
            history.append(row)
            if peak > 500:
                extra.append(
                    dict(
                        row=row,
                        nodes=tags[tag][0],
                        attached=attached,
                        stress=stress,
                        strain=strain,
                    )
                )

    from types import SimpleNamespace

    confined = {int(t) for t in d.assignments}
    history = []
    extra = []
    view = SimpleNamespace(
        ops=Probe(), layered=h.layered, confined=h.confined, driver=h.driver
    )
    try:
        accepted, rejected = dyn.replay(view, pier, d, dt, True)
        peak = max(history, key=lambda x: abs(x[5]))
        info = dict(
            peak=peak,
            rejected=rejected,
            end=accepted[-1][0],
            motion=d.input_sha256,
            model=d.model,
            dt=dt,
            solver=api.version(),
            detail=extra,
        )
        with dest.with_suffix(".csv").open("x", newline="") as file:
            csv.writer(file).writerows(
                [
                    [
                        "time_s",
                        "iters",
                        "test",
                        "node",
                        "dof",
                        "residual_kN",
                        "panel",
                        "wall",
                        "confined",
                        "largest_end_kN",
                        "max_section_deformation",
                        "max_section_resultant",
                        "end_sum_kN",
                    ],
                    *history,
                ]
            )
        with dest.with_suffix(".json").open("x") as f:
            json.dump(info, f, allow_nan=False)
        print(dest.name, peak, len(rejected), info["end"], flush=True)
    finally:
        api.wipe()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repeat", type=int)
    p.add_argument("step_ms", choices=[10, 5], type=int)
    args = p.parse_args()
    import edge_history as h

    study = Path("M6_Edge_Kobe")
    folder = study / "Load_Path" / "E16_Repeats"
    folder.mkdir(exist_ok=True)
    dest = folder / f"Trace_{args.repeat}_{args.step_ms}ms"
    if dest.with_suffix(".json").exists() or dest.with_suffix(".csv").exists():
        raise FileExistsError(dest)
    trace(
        h,
        study,
        dyn.inputs(h, pier, study, "YX", 16, True, 2.74),
        args.step_ms / 1000,
        dest,
    )
