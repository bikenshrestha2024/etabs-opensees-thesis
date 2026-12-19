"""Check if tighter local tests change the post-commit wall-corner imbalance."""

import argparse
import csv
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

if __package__:
    from . import m6_corner_trial as corner
else:
    import m6_corner_trial as corner


def captures(ops):
    fields = []
    for gp in (1, 2, 3, 4):
        for layer in (1, 4, 7):
            result = ops.eleResponse(106138, "material", gp, "fiber", layer, "stress")
            if len(result) != 5:
                raise ValueError("Missing five-component stress")
            fields.extend(result)
    return fields


def compare(args):
    root = Path.cwd()
    sys.path.insert(0, str(root))
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[k] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import psutil
    import numpy as np
    import edge_history as h
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    study = root / "M6_Edge_Kobe"
    d = corner.load_case(h, pier, dyn, study)
    d.patch = corner.floor_patch(h, study / "XY_02")
    target = (
        study
        / "Load_Path/Corner"
        / (args.test + "_" + str(args.split) + "_" + str(args.attempt))
    )
    if args.control != "native":
        target = target.with_name(args.control + "_" + target.name)
    if target.with_suffix(".csv").exists() or target.with_suffix(".json").exists():
        raise FileExistsError(target)

    def guard():
        if psutil.virtual_memory().available < 1.5 * 2**30:
            raise RuntimeError("Low RAM")

    api = h.ops
    flags = []
    affected = d.top.assignments["106138"]["section_tag"]
    replacements = []

    def section(proxy, tag, props, cage, zone, peer):
        class Isolate:
            def __getattr__(self, key):
                return getattr(proxy, key)

            def nDMaterial(self, kind, material, *values):
                if material != tag or kind != "FSAM":
                    return proxy.nDMaterial(kind, material, *values)
                replacements.append(tag)
                if args.control == "singleElastic":
                    return proxy.nDMaterial(
                        "ElasticIsotropic", tag, props["E"], props["nu"]
                    )
                return proxy.nDMaterial(
                    "PlasticDamageConcretePlaneStress",
                    tag,
                    props["E"],
                    props["nu"],
                    1000 * abs(peer["wall_concrete"]["ft"]),
                    1000 * abs(float(cage["confined_fcc_mpa"])),
                )

        replace = args.control == "allDamage" or (
            args.control != "native" and tag == affected
        )
        return h.confined.section(
            Isolate() if replace else proxy, tag, props, cage, zone, peer
        )

    class Probe:
        def __getattr__(self, k):
            return getattr(api, k)

        def analyze(self, *a):
            if len(a) > 1:
                if args.test == "force":
                    api.test("NormUnbalance", 1e-4, 48, 0)
                if args.test == "tight":
                    api.test("NormDispIncr", 1e-10, 48, 0)
            code = api.analyze(*a)
            if code == 0 and len(a) > 1:
                self.before = captures(api)
            return code

        def reactions(self, *a):
            api.reactions(*a)
            after = captures(api)
            changes = np.abs(np.asarray(after) - self.before).reshape(4, 3, 5)
            if not np.isfinite(changes).all():
                raise ValueError("Nonfinite fiber")
            flags.append(
                dict(
                    test=api.testNorms()[api.testIter() - 1],
                    core_delta_kPa=float(changes[:, 1].max()),
                    cover_delta_kPa=float(changes[:, [0, 2]].max()),
                )
            )

    env = SimpleNamespace(
        **{**vars(h), "ops": Probe(), "confined": SimpleNamespace(section=section)}
    )
    try:
        m, rows, rejects, reason = corner.replay(
            env, pier, d, "slab", args.split, guard, False
        )
    finally:
        api.wipe()
    if not rows or len(rows) != len(flags):
        raise ValueError("Missing states")
    for row, extra in zip(rows, flags, strict=True):
        row.update(extra)
    if (
        len(set(replacements))
        != {"singleElastic": 1, "singleDamage": 1, "allDamage": 80, "native": 0}[
            args.control
        ]
    ):
        raise ValueError("Unexpected number of changed sections")
    summary = dict(
        control=args.control,
        replaced=replacements,
        model=h.read(study / "XY_02/Progress.json")["scope"]["model_sha256"],
        test=args.test,
        split=args.split,
        reached=rows[-1]["time_s"],
        rejections=len(rejects),
        reason=reason,
        peak=max(rows, key=lambda r: r["max_free_kN"]),
        at_259=next((r for r in rows if abs(r["time_s"] - 2.59) < 1e-8), None),
    )
    with target.with_suffix(".csv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    target.with_suffix(".json").write_text(
        json.dumps(summary, indent=2, allow_nan=False, default=float)
    )
    print(
        target.name,
        summary["reached"],
        len(rejects),
        summary["peak"]["max_free_kN"],
        summary["at_259"],
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("test", choices=["reference", "tight", "force"])
    parser.add_argument("split", type=int, choices=[1, 2])
    parser.add_argument("attempt", type=int)
    parser.add_argument(
        "--control",
        choices=["native", "singleElastic", "singleDamage", "allDamage"],
        default="native",
    )
    compare(parser.parse_args())
