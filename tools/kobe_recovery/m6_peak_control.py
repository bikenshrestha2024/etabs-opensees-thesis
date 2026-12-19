"""Prescribed XY and YX wall cuts with independent strength and strain checks."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

if __package__:
    from . import m6_corner_trial as corner, m6_east_controls as east
else:
    import m6_corner_trial as corner, m6_east_controls as east


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def limits(x, y, xy):
    """Principal in-plane stress, or strain with half engineering shear."""
    mid = (x + y) * 0.5
    radius = math.hypot((x - y) * 0.5, xy)
    return mid - radius, mid + radius


def record(api):
    readings = []
    for gp in range(1, 5):
        for layer in (1, 4, 7):
            which = (106138, "material", gp, "fiber", layer)
            e = api.eleResponse(*which, "strain")
            s = api.eleResponse(*which, "stress")
            if len(e) != 5 or len(s) != 5 or not all(map(math.isfinite, e + s)):
                raise ValueError("Invalid local shell reading")
            readings.append(
                dict(
                    gp=gp,
                    layer=layer,
                    ex=e[0],
                    ey=e[1],
                    gamma=e[2],
                    sx_kPa=s[0],
                    sy_kPa=s[1],
                    tau_kPa=s[2],
                    min_strain=limits(e[0], e[1], e[2] * 0.5)[0],
                    min_kPa=limits(*s[:3])[0],
                    max_kPa=limits(*s[:3])[1],
                )
            )
    return readings


def checked_card(card, initial):
    if (
        len(card) != 8
        or len(initial) != 3
        or not all(math.isfinite(x) for x in card)
        or not all(
            math.isclose(x, y, rel_tol=1e-10)
            for x, y in zip(card[:3], initial, strict=True)
        )
        or not (
            card[0] > card[3] > card[2] > 0 and 0 <= card[4] < 1 and min(card[5:]) > 0
        )
    ):
        raise ValueError("Invalid concrete input or changed initial parameters")
    return tuple(card)


def prepare(h, study, variant):
    changed = {}
    law = study / "Load_Path/Law"
    files = {}
    cards = {}
    web = None
    reference = study / "XY_02/Confined_Wall_Panels.json"
    if variant in {"core", "both"}:
        f = law / "Calibrated.json"
        cards = json.loads(f.read_bytes())["by_section_tag"]
        files[f.name] = digest(f)
        panels = json.loads(reference.read_bytes())["panel_assignments"]
        if (
            set(cards) != {str(p["section_tag"]) for p in panels.values()}
            or len(cards) != 3000
        ):
            raise ValueError("Incomplete calibrated material library")
        trial = json.loads((law / "Trial.json").read_bytes())
        if trial["inputs_sha256"]["YX/Confined_Wall_Panels.json"] != digest(reference):
            raise ValueError("Different section assignments")
    if variant in {"web", "both"}:
        f = law / "WebFit.json"
        web = json.loads(f.read_bytes())["args"]
        files[f.name] = digest(f)

    class Web(h.layered.LayeredSectionTags):
        def nDMaterial(self, kind, tag, *args):
            if web is not None and kind == "PlasticDamageConcretePlaneStress":
                if tag != 11 or len(args) != 4:
                    raise ValueError("Wrong cover tag")
                args = checked_card(web, args[:3])
                changed[tag] = args
            return super().nDMaterial(kind, tag, *args)

    def section(proxy, tag, props, cage, zone, peer):
        class Core:
            def __getattr__(self, k):
                return getattr(proxy, k)

            def nDMaterial(self, kind, material, *args):
                if kind != "FSAM" or not cards:
                    return proxy.nDMaterial(kind, material, *args)
                if material != tag or args[4:6] != (0.0, 0.0) or tag in changed:
                    raise ValueError("Unknown core, duplicate or reinforcement")
                card = checked_card(
                    cards[str(tag)],
                    (props["E"], props["nu"], 1000 * abs(peer["wall_concrete"]["ft"])),
                )
                changed[tag] = card
                return proxy.nDMaterial("PlasticDamageConcretePlaneStress", tag, *card)

        return h.confined.section(Core(), tag, props, cage, zone, peer)

    env = SimpleNamespace(
        **{
            **vars(h),
            "layered": SimpleNamespace(
                **{**vars(h.layered), "LayeredSectionTags": Web}
            ),
            "confined": SimpleNamespace(section=section),
        }
    )
    return env, changed, files


def xy(h, pier, dyn, study, dest, variant, guard, split, attempt):
    name = f"{variant}_XY_{split}_{attempt}"
    out = dest / name
    if any(dest.glob(name + ".*")):
        raise FileExistsError(out)
    d = corner.load_case(h, pier, dyn, study)
    d.patch = corner.floor_patch(h, study / "XY_02")
    env, changed, files = prepare(h, study, variant)
    api = h.ops
    samples = []

    class Probe:
        def __getattr__(self, k):
            return getattr(api, k)

        def analyze(self, *a):
            if len(a) > 1:
                api.test("NormDispIncr", 1e-10, 48, 0)
            return api.analyze(*a)

        def reactions(self, *a):
            api.reactions(*a)
            samples.append(record(api))

    env.ops = Probe()
    try:
        model, rows, rejected, reason = corner.replay(
            env, pier, d, "slab", split, guard, False
        )
    finally:
        api.wipe()
    expected = (80 if variant in ("core", "both") else 0) + int(
        variant in ("web", "both")
    )
    if len(changed) != expected or not rows or len(samples) != len(rows):
        raise ValueError("Missing material or response samples")
    allpts = [
        dict(time_s=r["time_s"], **s)
        for r, step in zip(rows, samples, strict=True)
        for s in step
    ]
    info = dict(
        variant=variant,
        model=d.top.model,
        split=split,
        attempt=attempt,
        materials=files,
        version=api.version(),
        steps=len(rows),
        changed=len(changed),
        accepted=rows[-1]["time_s"],
        target=corner.END,
        reason=reason,
        rejected=rejected,
        peak={
            k: max(rows, key=lambda r: abs(r[k]))[k]
            for k in (
                "max_free_kN",
                "r4080_y_kN",
                "r2434_z_kN",
                "wall16_y_kN",
                "wall557_y_kN",
                "edge_strain",
            )
        },
        at_259=next((r for r in rows if abs(r["time_s"] - 2.59) < 1e-9), None),
        panel=106138,
        scope="Fixed lower cut, prescribed in-plane motion, estimated axial load. No imposed FVD forces. Peak fits are monotonic controls only.",
        files={},
    )
    for group, is_core in (("cover", False), ("core", True)):
        g = [r for r in allpts if (r["layer"] == 4) == is_core]
        info[group] = {
            k: (max if k == "max_kPa" else min)(g, key=lambda r: r[k])
            for k in ("min_strain", "min_kPa", "max_kPa")
        }
    for ext, data in ((".csv", rows), (".layers.csv", allpts)):
        path = out.with_suffix(ext)
        with path.open("x", newline="") as f:
            w = csv.DictWriter(f, list(data[0]))
            w.writeheader()
            w.writerows(data)
        info["files"][path.name] = digest(path)
    with out.with_suffix(".json").open("x") as f:
        json.dump(info, f, indent=2, allow_nan=False)
    print(name, info["accepted"], len(rejected), info["peak"], flush=True)


def gravity(h, pier, dyn, study, dest):
    """Rebuild the original five static increments independently before a local replay."""
    d = corner.load_case(h, pier, dyn, study)
    d.patch = corner.floor_patch(h, study / "XY_02")
    api = h.ops
    data = []

    class Probe:
        def __getattr__(self, k):
            return getattr(api, k)

        def analyze(self, count):
            if count != 5:
                raise ValueError("Expected five preload increments")
            for i in range(5):
                if api.analyze(1) != 0 or abs(api.getTime() - 0.2 * (i + 1)) > 1e-10:
                    raise RuntimeError("Gravity state")
                data.extend(dict(time_s=api.getTime() - 1, **s) for s in record(api))
            return 0

    try:
        corner.build(SimpleNamespace(**{**vars(h), "ops": Probe()}), pier, d, "slab")
    finally:
        api.wipe()
    with (dest / "original_XY_1_1.gravity.csv").open("x", newline="") as f:
        w = csv.DictWriter(f, list(data[0]))
        w.writeheader()
        w.writerows(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("variant", choices=("original", "core", "web", "both"))
    p.add_argument("--split", choices=(1, 2), type=int, default=1)
    p.add_argument("--attempt", type=int, default=1)
    p.add_argument("--yx", action="store_true")
    p.add_argument("--gravity", action="store_true")
    args = p.parse_args()
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import psutil

    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])

    def guard():
        if (
            proc.memory_info().peak_wset > 1024**3
            or psutil.virtual_memory().available < 1.5 * 1024**3
        ):
            raise RuntimeError("Low RAM")
        return proc.memory_info().peak_wset / 1024**2

    sys.path.insert(0, str(Path.cwd()))
    import edge_history as h
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    study = Path.cwd() / "M6_Edge_Kobe"
    dest = study / "Load_Path/Law/Cuts"
    dest.mkdir(exist_ok=True, parents=True)
    if args.gravity:
        if args.variant != "original" or args.yx:
            raise ValueError("Only gravity for original XY")
        gravity(h, pier, dyn, study, dest)
    elif args.yx:
        for level in east.CASES:
            env, changed, files = prepare(h, study, args.variant)
            east.run(
                study, env, pier, level, guard, control=(args.variant, changed, files)
            )
    else:
        xy(h, pier, dyn, study, dest, args.variant, guard, args.split, args.attempt)


if __name__ == "__main__":
    main()
