"""Controlled YX east wall replays. See m6_east_controls.py.md for scope and units."""

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

if __package__:
    from . import m6_pier_dynamic as dyn
else:
    import m6_pier_dynamic as dyn

END = 2.74
CASES = {16: (4372, 1.75), 18: (4311, 2.74)}
COLUMNS = (
    "t_s",
    "dt_s",
    "boundary_error",
    "iterations",
    "rhs_mixed",
    "free_force_kN",
    "free_moment_kNm",
    "corner_Y_kN",
    "corner_UY_m",
    "base_X_kN",
    "base_Y_kN",
    "base_Z_kN",
)


def replacement(h, changed):
    """Intercept only the concrete matrix. Delegate steel, covers and wrapping unchanged."""

    def section(api, tag, props, cage, zone, peer):
        class Core:
            def __getattr__(self, key):
                return getattr(api, key)

            def nDMaterial(self, kind, material, *values):
                if kind != "FSAM":
                    return api.nDMaterial(kind, material, *values)
                dyn.check(
                    material == tag
                    and tag not in changed
                    and values[4:6] == (0.0, 0.0),
                    "Unexpected core or steel",
                )
                strength = 1000 * abs(float(cage["confined_fcc_mpa"]))
                args = [
                    props["E"],
                    props["nu"],
                    1000 * abs(peer["wall_concrete"]["ft"]),
                    strength,
                ]
                changed[tag] = args
                return api.nDMaterial("PlasticDamageConcretePlaneStress", tag, *args)

        return h.confined.section(Core(), tag, props, cage, zone, peer)

    return SimpleNamespace(**{**vars(h), "confined": SimpleNamespace(section=section)})


def common(rows, end):
    """Require every 10 ms sample in the comparison window. Ignore intermediate commits."""
    found = {}
    for row in rows:
        t = row["t_s"]
        k = round(t * 100)
        if t <= end + 1e-9 and abs(k / 100 - t) < 1e-9:
            dyn.check(k not in found, "Duplicate commit")
            found[k] = row
    dyn.check(
        list(found) == list(range(1, round(100 * end) + 1)),
        "Incomplete comparison clock",
    )
    return list(found.values())


def metrics(rows, displacements, edge_height):
    """Dynamic cut stiffness proxy uses opposing reactions at the drift extrema."""

    def column(name):
        return [r[name] for r in rows]

    values = {}
    for axis, u in zip("XY", displacements, strict=True):
        force = column(f"base_{axis}_kN")
        dyn.check(len(force) == len(u) and max(u) > min(u), "Missing drift range")
        lo, hi = (
            min(range(len(u)), key=u.__getitem__),
            max(range(len(u)), key=u.__getitem__),
        )
        values[f"chord_{axis}_kN_m"] = float((force[lo] - force[hi]) / (u[hi] - u[lo]))
    for axis in "XYZ":
        values[f"peak_{axis}_kN"] = max(map(abs, column(f"base_{axis}_kN")))
    disp = column("corner_UY_m")
    values["corner_Y_range_ratio"] = (max(disp) - min(disp)) / edge_height
    return values


def comparison(d, pier, reference, control, corner, end):
    """Compare both responses at identical prescribed web-centre motion."""
    a, b = common(reference, end), common(control, end)
    motion = d.motion[1 : len(a) + 1]
    u = pier.displacement(motion, 18.0, 9.0, d.height)[:2]
    dz = float(d.xyz[corner][2] - d.xyz[d.base[0]][2])
    x, y = (metrics(table, u, dz) for table in (a, b))
    return {
        "end_s": end,
        "samples": len(a),
        "native": x,
        "damage": y,
        "change_pct": {
            k: 100 * (y[k] / v - 1) if v != 0 else None for k, v in x.items()
        },
        "max_abs_action_delta_kN": {
            axis: max(
                abs(r[f"base_{axis}_kN"] - s[f"base_{axis}_kN"])
                for r, s in zip(a, b, strict=True)
            )
            for axis in "XYZ"
        },
    }


def baseline(study, d, level, corner, dt, api):
    path = study / "Load_Path" / f"Dynamic_YX_E{level}_rayleigh_{round(dt * 1000)}ms"
    info = json.loads(path.with_suffix(".json").read_text())
    checks = {
        "level": level,
        "watched": corner,
        "dt": dt,
        "case": "YX",
        "east": True,
        "target_s": END,
        "version": api.version(),
        "confined_sections_verified": 40,
        "model_sha256": d.model,
        "motion_sha256": d.input_sha256,
        "alpha_M": d.damping["alpha_mass_per_s"],
        "beta_Kinit": d.damping["beta_initial_stiffness_s"],
        "wall_mass_t": sum(d.masses.values()),
        "proxy_kN": sum(d.loads.values()),
        "skipped_substeps": d.extra,
        "wall_objects": sorted({p["object"] for p in d.panels}),
    }
    dyn.check(
        all(info[k] == v for k, v in checks.items()), "Mismatch with native reference"
    )
    with path.with_suffix(".csv").open() as f:
        reader = csv.DictReader(f)
        dyn.check(tuple(reader.fieldnames) == COLUMNS, "Unknown baseline format")
        rows = [{k: float(v) for k, v in r.items()} for r in reader]
    dyn.check(
        len(rows) == info["steps"]
        and rows[-1]["t_s"] == info["accepted_s"]
        and all(max(abs(r[k]) for r in rows) == v for k, v in info["peak_abs"].items()),
        "Native baseline data",
    )
    return rows, checks, path


def run(study, h, pier, level, guard, *, control=None):
    corner, end = CASES[level]
    folder = study / "Load_Path/EastControls"
    if control:
        variant, changed, files = control
        folder = study / "Load_Path/Law/Cuts"
    folder.mkdir(exist_ok=True)
    d = dyn.inputs(h, pier, study, "YX", level, True, END)
    expected = (18.0, 12.0, (level - 1) * 3.8 + 2.3 / 3)
    dyn.check(math.dist(d.xyz[corner], expected) < 1e-7, "Wrong corner")
    expected_tags = {
        d.assignments[str(t)]["section_tag"]
        for t in d.tags.values()
        if str(t) in d.assignments
    }
    for dt in (0.01, 0.005):
        guard()
        base, checks, path = baseline(study, d, level, corner, dt, h.ops)
        out = folder / f"E{level}_{round(dt * 1000)}ms"
        if control:
            out = out.with_name(variant + "_YX_" + out.name)
        dyn.check(
            not any(out.with_suffix(ext).exists() for ext in (".json", ".csv")),
            "Output exists",
        )
        if control:
            changed.clear()
            env = h
        else:
            changed = {}
            env = replacement(h, changed)
        try:
            data, rejected = dyn.replay(env, pier, d, dt, True, corner)
        finally:
            h.ops.wipe()
        guard()
        dyn.check(
            set(changed)
            == (
                (expected_tags if not control or variant in ("core", "both") else set())
                | ({11} if control and variant in ("both", "web") else set())
            )
            and len(expected_tags) == 40,
            "Wrong replacement count",
        )
        rows = [dict(zip(COLUMNS, r, strict=True)) for r in data]
        dyn.check(
            rows and all(math.isfinite(x) for r in rows for x in r.values()),
            "Invalid response",
        )
        dyn.check(
            all(
                abs(r["rhs_mixed"] - max(r["free_force_kN"], r["free_moment_kNm"]))
                < 1e-7
                for r in rows
            ),
            "RHS mismatch",
        )
        reached = rows[-1]["t_s"]
        summary = {
            **checks,
            "base_receipt": path.name,
            "base_csv_sha256": h.digest(path.with_suffix(".csv")),
            "material": "PlasticDamageConcretePlaneStress",
            "E_nu_ft_fc_kPa_by_tag": changed,
            "accepted_s": reached,
            "steps": len(rows),
            "rejected": rejected,
            "peak_RSS_MiB": guard(),
            "peak_abs": {k: max(abs(r[k]) for r in rows) for k in COLUMNS[2:]},
            "peak_imposed_centre_drift_XY": [
                float(max(abs(a))) for a in d.motion[:, 1:3].T
            ],
            "common": comparison(d, pier, base, rows, corner, end)
            if reached >= end - 1e-9
            else None,
            "scope": "Prescribed interstorey motion. Fixed lower cut. Estimated axial loading. No calibrated damage law or building response prediction.",
        }
        if control:
            summary.pop("E_nu_ft_fc_kPa_by_tag")
            summary.update(
                variant=variant,
                materials=files,
                changes=changed,
                material="M6 sensitivity control",
                scope="Prescribed motion under proxy axial load. Monotonic compression controls only.",
            )
        receipt = json.dumps(summary, indent=2, allow_nan=False)
        with out.with_suffix(".csv").open("x", newline="") as f:
            w = csv.DictWriter(f, COLUMNS)
            w.writeheader()
            w.writerows(rows)
        with out.with_suffix(".json").open("x") as f:
            f.write(receipt)
        print(out.name, reached, len(rejected), summary["peak_abs"], flush=True)


def main(root):
    import psutil

    process = psutil.Process()
    process.cpu_affinity([process.cpu_affinity()[-1]])
    process.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    for name in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"

    def guard():
        peak = process.memory_info().peak_wset / 2**20
        dyn.check(
            peak < 1024 and psutil.virtual_memory().available > 1.5 * 2**30,
            "Memory guard",
        )
        return peak

    guard()
    sys.path.insert(0, str(root))
    import edge_history as h
    import m6_pier as pier

    for level in CASES:
        guard()
        run(root / "M6_Edge_Kobe", h, pier, level, guard)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root.resolve())
