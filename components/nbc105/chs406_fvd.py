"""Reduced-mode FVD sizing for CHS406, M45 net concrete and P28.
[REF docs/validation/CHS406_FVD.md]
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from components.nbc105 import chs406, chs457, p28_move
from components.nbc105.p28_linear import require, save, sha256_file
from components.sections import fvd_building_sizing as sizing

PAIRS = {"M2": "M1", "M4": "M3", "M6": "M5"}
CARD = sizing.damper_card()


def _memory(headroom_mib):
    """Queue single-thread operations without changing any modes, records or tolerances."""
    import time
    import psutil

    for _ in range(180):
        if psutil.virtual_memory().available >= headroom_mib * 1024**2:
            return
        time.sleep(5)
    raise MemoryError(f"Need {headroom_mib} MiB available before the next operation")


def _verify_links(name, links):
    expected = (13, 25) if name == "M6" else (13,) if name in PAIRS else ()
    require(
        Counter((leg["storey"], leg["axis"]) for leg in links)
        == {
            (level, axis): count
            for level in expected
            for axis, count in (("X", 8), ("Y", 12))
        },
        "damper layout",
    )
    for key in ("tag", "source_frame"):
        require(len({leg[key] for leg in links}) == len(links), "duplicate damper")
    require(
        len({tuple(sorted((l["node_i"], l["node_j"]))) for l in links}) == len(links),
        "duplicate pins",
    )
    require(
        CARD["alpha"] == 0.4
        and CARD["Cd"] == 5200
        and all(leg["parameters"] == CARD and leg["cd_factor"] == 1 for leg in links),
        "damper card",
    )


def _domain(root, name, study=None):
    script = root / "OpenSees_Python" / chs457.EXPORT / (name + ".py")
    spec = chs406.plan(root, name, study=study)
    source = script.read_bytes()
    require(hashlib.sha256(source).hexdigest() == chs457.SOURCE[name], "changed source")
    ns = {"__name__": "_sizing_basis", "__file__": str(script)}
    exec(  # noqa: S102 - the source is hash-checked above
        compile(
            p28_move.rewrite(source.decode("utf-8-sig"), spec), str(script), "exec"
        ),
        ns,
    )
    data, model = ns["INPUT"], ns["MODEL"]
    require(
        len(set(model["supports"])) == 32 and model["model_sha256"] == spec["model"],
        "wrong model",
    )
    _verify_links(name, model["dampers"])
    spec.update(
        reference_full_kN=data["fullWeight"],
        reference_seismic_kN=sum(data["weights"]),
        reference_model=model["model_sha256"],
    )
    identity = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    return ns, identity, spec


def modal_basis(root, study, name):
    """Extract mass-normalized leg and floor modes on the pinned domain. [REF docs/validation/CHS406_FVD.md]"""
    from threadpoolctl import threadpool_limits

    from components.ui.opensees_studio_case import load_case

    require(name in chs406.PRIORITY, "layout")
    _memory(2070 if study.name == chs406.NET20 else 3072)
    folder = study / "FVD_Work" / name
    folder.mkdir(parents=True, exist_ok=True)
    ns, identity, spec = _domain(root, name, study)
    links = ns["MODEL"]["dampers"]
    ops = ns["ops"]
    modes = sizing.MODES
    expected = ns["INPUT"]["preloadWeight"] + sum(spec["storey_kN"])
    try:
        with threadpool_limits(limits=1):
            reactions = ns["_gravity"]("uls")
            np.testing.assert_allclose(reactions[:, 2].sum(), expected, rtol=1e-7)
            values = np.array(
                ops.eigen(
                    "PythonSparse",
                    modes,
                    {"solver": ns["SparseEigen"](), "scheme": "CSR"},
                )
            )
            require(
                len(values) == modes and np.all(np.isfinite(values) & (values > 0)),
                "eigenvalues",
            )
            periods = 2 * np.pi / np.sqrt(values)
            tags = ops.getNodeTags()
            at = {n: i for i, n in enumerate(tags)}
            mass, xyz = (
                np.array([read(n) for n in tags])
                for read in (ops.nodeMass, ops.nodeCoord)
            )
            masters = [at[n] for n in ns["INPUT"]["masters"]]
            foot, top = ([at[leg[k]] for leg in links] for k in ("node_i", "node_j"))
            line = xyz[top] - xyz[foot]
            if links:
                line /= np.linalg.norm(line, axis=1)[:, None]
            gammas, shapes, axial = [], [], []
            for mode in range(1, modes + 1):
                phi = np.array([ops.nodeEigenvector(n, mode) for n in tags])
                phi /= np.sqrt((mass * phi * phi).sum())
                gammas.append((mass[:, :2] * phi[:, :2]).sum(0))
                shapes.append(phi[masters])
                axial.append(((phi[top, :3] - phi[foot, :3]) * line).sum(1))
    finally:
        ops.wipe()
    total = mass[:, :2].sum(0)
    share = 100 * np.square(gammas).sum(0) / total
    require(np.all((share >= 90) & (share < 100.001)), "mass coverage")
    case = load_case(root / name)
    floors = sorted(case.payload["diaphragms"], key=lambda f: f["master_xyz"][2])
    require(
        [f["master_tag"] for f in floors] == ns["INPUT"]["masters"], "floor identity"
    )
    plan = [xyz[[at[n] for n in f["slave_node_tags"] if n in at], :2] for f in floors]
    np.savez(
        folder / "Modes.npz",
        periods=periods,
        gammas=gammas,
        shapes=shapes,
        axial=np.array(axial).T,
        floor_xyz=xyz[masters],
        bounds=[[p.min(0), p.max(0)] for p in plan],
        base_z=case.payload["base_z_m"],
        mass=total,
        pct=share,
    )
    info = {
        "layout": name,
        "model_sha256": identity,
        "links": links,
        "braces": len(spec["changes"]),
        "modes": modes,
        "preload_kN": expected,
        "mass_percent": share.tolist(),
        "first_periods_s": periods[:3].tolist(),
        "basis_sha256": sha256_file(folder / "Modes.npz"),
    }
    (folder / "Basis.json").write_text(
        json.dumps(info, allow_nan=False), encoding="utf8"
    )
    print(name, info["first_periods_s"], share, flush=True)


def _verified(study, name):
    folder = study / "FVD_Work" / name
    run = study / "Run" / name
    hashes = json.loads((run / "Verified.json").read_bytes())
    for key in ("complete.json", "Trial.json", "uls_modes.csv"):
        require(sha256_file(run / key) == hashes[key], f"{name} changed {key}")
    report = json.loads((run / "complete.json").read_bytes())
    require(
        report["layout"] == name and report["stage"] == "all", "partial linear solve"
    )
    b = sizing.load_basis(folder, model_sha256=report["model_sha256"])
    require(
        name == b["layout"] and b["basis_sha256"] == sha256_file(folder / "Modes.npz"),
        "basis identity",
    )
    _verify_links(name, b["links"])
    require(b["axial"].shape == (len(b["links"]), sizing.MODES), "mode shape")
    trial = json.loads((run / "Trial.json").read_bytes())
    require(
        not {str(leg["source_frame"]) for leg in b["links"]}
        & {str(row["member"]) for row in trial["changes"].values()},
        "damper host retained",
    )
    require(b["braces"] == len(trial["changes"]), "brace count")
    np.testing.assert_allclose(
        b["preload_kN"], report["inputs"]["preloadWeight"], rtol=1e-8
    )
    np.testing.assert_allclose(
        b["mass"] * 9.81, sum(report["inputs"]["weights"]), rtol=1e-8
    )
    modes = np.loadtxt(run / "uls_modes.csv", delimiter=",")
    require(modes.shape == (40, 5), "ULS mode table")
    np.testing.assert_allclose(b["periods"][:40], modes[:, 0], rtol=1e-6, atol=0)
    np.testing.assert_allclose(
        np.square(b["gammas"][:40]).sum(0) * 100 / b["mass"],
        modes[:, 3:].sum(0),
        rtol=1e-6,
    )
    trace = {
        "layout": name,
        "model_sha256": b["model_sha256"],
        "basis_sha256": b["basis_sha256"],
        "modes": sizing.MODES,
        "T1_s": b["periods"][0],
        "preload_kN": b["preload_kN"],
        "seismic_weight_kN": sum(report["inputs"]["weights"]),
        "mass_X_pct": b["pct"][0],
        "mass_Y_pct": b["pct"][1],
        "max_period_change_s": np.abs(b["periods"][:40] - modes[:, 0]).max(),
    }
    for state in ("uls", "sls"):
        for axis in ("X", "Y"):
            mrsm = report[state]["mrsm"][axis + "_E0"]
            esm = report[state]["reference"][axis]["esm_kN"]
            np.testing.assert_allclose(
                mrsm["scaled_kN"], max(esm, mrsm["raw_kN"]), rtol=1e-8
            )
            require(mrsm["displacement_factor"] == 1, "scaled displacement")
            trace.update(
                {
                    state + "_" + axis + "_" + key: value
                    for key, value in (
                        ("esm_kN", esm),
                        ("raw_kN", mrsm["raw_kN"]),
                        ("scale", mrsm["scale"]),
                        ("scaled_kN", mrsm["scaled_kN"]),
                    )
                }
            )
    return b, trace


def _paired(motions):
    from components.nbc105.constants import GRAVITY_M_S2

    pairs = {}
    meta = []
    for row in motions:
        comp = pairs.setdefault(row["event"], {})
        require(row["component"] not in comp, "duplicate component")
        comp[row["component"]] = row
    require(
        len(pairs) == 8 and all(set(pair) == {"A", "B"} for pair in pairs.values()),
        "eight complete pairs",
    )
    waves = {}
    for event, pair in pairs.items():
        dt = pair["A"]["dt"]
        require(dt > 0 and pair["B"]["dt"] == dt, "unsynchronised pair")
        common = min(r["npts"] for r in pair.values())
        x = []
        for key in ("A", "B"):
            row = pair[key]
            path = Path(row["samples_path"])
            require(sha256_file(path) == row["content_hash"], "changed motion")
            data = np.loadtxt(path)
            require(
                data.shape == (row["npts"],) and np.isfinite(data).all(),
                "motion samples",
            )
            tail = len(data) - common
            require(
                tail == 0 or (tail == 1 and event == "Loma Prieta" and key == "B"),
                "component tail",
            )
            x.append(data[:common])
            meta.append(
                {
                    "event": event,
                    "component": key,
                    "dt_s": dt,
                    "npts": len(data),
                    "used": common,
                    "excluded": tail,
                    "samples_sha256": row["content_hash"],
                    "source_sha256": row["source_sha256"],
                }
            )
        waves[event] = (np.column_stack(x) * GRAVITY_M_S2, dt)
    return waves, meta


def _simulate(b, waves):
    rows, devices = [], []
    links = b["links"]
    for event, (xy, dt) in waves.items():
        for orientation, ground in (("XY", xy), ("YX", xy[:, ::-1])):
            for factor in sizing.FACTORS if links else (1.0,):
                out = sizing.respond(b, ground, dt, CARD, factor=factor)
                case = {
                    "layout": b["layout"],
                    "event": event,
                    "orientation": orientation,
                    "cd": CARD["Cd"] if links else None,
                    "factor": factor,
                    "legs": len(links),
                }
                row = dict(
                    case,
                    force_kN=out["force"].max(initial=0),
                    speed_m_s=out["speed"].max(initial=0),
                    stroke_mm=out["stroke"].max(initial=0) * 1000,
                    energy_kJ=out["energy"].sum(),
                    energy_error=out["energy_error"],
                )
                for i, axis in enumerate("XY"):
                    row[f"drift_{axis}_percent"] = out["drift"][i].max() * 100
                    row[f"storey_{axis}"] = int(out["drift"][i].argmax()) + 1
                    row[f"roof_{axis}_mm"] = out["roof"][i] * 1000
                rows.append(row)
                for i, l in enumerate(links):
                    devices.append(
                        dict(
                            row,
                            tag=l["tag"],
                            force_kN=out["force"][i],
                            speed_m_s=out["speed"][i],
                            stroke_mm=1000 * out["stroke"][i],
                            energy_kJ=out["energy"][i],
                        )
                    )
    return rows, devices


def _envelope(links, records):
    for l in links:
        rows = [r for r in records if r["tag"] == l["tag"]]
        require(len(rows) == 48, "incomplete device")
        by = {
            k: max(rows, key=lambda r: r[k])
            for k in ("force_kN", "speed_m_s", "stroke_mm")
        }
        demand = sizing.demands(rows)[0]
        item = {
            k: l[k]
            for k in (
                "tag",
                "axis",
                "bay",
                "storey",
                "node_i",
                "node_j",
                "source_frame",
            )
        }
        item.update(layout=rows[0]["layout"], **CARD)
        item.update(
            {
                k: demand[k]
                for k in (
                    "peak_force_kN",
                    "peak_speed_m_s",
                    "peak_stroke_mm",
                    "design_force_kN",
                    "design_stroke_mm",
                    "passes",
                )
            }
        )
        for k, row in by.items():
            item[k + "_case"] = f"{row['event']} {row['orientation']} {row['factor']}"
        yield item


def _comparisons(rows, bases):
    peaks = {}
    for n in chs406.PRIORITY:
        nominal = [r for r in rows if r["layout"] == n and r["factor"] == 1.0]
        require(len(nominal) == 16, "incomplete nominal suite")
        b = bases[n]
        d = {
            k: max(r[k] for r in nominal)
            for k in ("drift_X_percent", "drift_Y_percent", "roof_X_mm", "roof_Y_mm")
        }
        peaks[n] = max(d["drift_X_percent"], d["drift_Y_percent"])
        ref = PAIRS.get(n, "M0")
        yield dict(
            layout=n,
            braces=b["braces"],
            legs=len(b["links"]),
            FVD_storeys="/".join(map(str, sorted({l["storey"] for l in b["links"]}))),
            **d,
            reference=ref,
            peak_drift_change_pct=100 * (peaks[n] / peaks[ref] - 1),
            peak_drift_change_vs_M0_pct=100 * (peaks[n] / peaks["M0"] - 1),
        )


def _step_checks(bases, rows, waves):
    """Repeat the force, speed and travel governing pairs with half the inner step."""
    from threadpoolctl import threadpool_limits

    for name in PAIRS:
        mine = [r for r in rows if r["layout"] == name]
        for key, field, scale in (
            ("force_kN", "force", 1),
            ("speed_m_s", "speed", 1),
            ("stroke_mm", "stroke", 1000),
        ):
            r = max(mine, key=lambda r: r[key])
            pair, dt = waves[r["event"]]
            ag = pair if r["orientation"] == "XY" else pair[:, ::-1]
            _memory(960)
            with threadpool_limits(limits=1):
                out = sizing.respond(
                    bases[name],
                    ag,
                    dt,
                    CARD,
                    factor=r["factor"],
                    step=sizing.STEP_S / 2,
                )
            half = out[field].max() * scale
            delta = abs(half / r[key] - 1)
            require(delta < 1e-3, "governing response step sensitivity exceeds 0.1%")
            yield {
                "layout": name,
                "quantity": key,
                "event": r["event"],
                "orientation": r["orientation"],
                "factor": r["factor"],
                "original": r[key],
                "half_step": half,
                "difference_pct": 100 * delta,
                "half_step_balance_error": out["energy_error"],
            }


def _screen(folder, waves, motions):
    """Reuse a reduced response only for the same motions, mode shapes and kernel."""
    from threadpoolctl import threadpool_limits

    from components.nbc105 import constants
    from components.nonlinear_time_history import damped_outrigger
    from tools.kobe_recovery import layout_kernel

    b = sizing.load_basis(folder)
    require(b["layout"] == folder.name, "basis layout")
    _verify_links(folder.name, b["links"])
    require(b["basis_sha256"] == sha256_file(folder / "Modes.npz"), "changed modes")
    files = [
        __file__,
        sizing.__file__,
        layout_kernel.__file__,
        constants.__file__,
        damped_outrigger.__file__,
        folder / "Basis.json",
    ]
    data = [motions, CARD, [sha256_file(Path(f)) for f in files]]
    key = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    cache = folder / "Elastic.json"
    receipt = folder / "Elastic.sha256"
    if (
        cache.is_file()
        and receipt.is_file()
        and receipt.read_text() == sha256_file(cache)
    ):
        result = json.loads(cache.read_bytes())
        if result["key"] == key:
            return result
    _memory(960)
    print("Elastic screening", folder.name, flush=True)
    with threadpool_limits(limits=1):
        records, legs = _simulate(b, waves)
    result = {"key": key, "records": records, "legs": legs}
    cache.write_text(json.dumps(result, allow_nan=False), encoding="utf8")
    receipt.write_text(sha256_file(cache), encoding="ascii")
    return result


def build(root, study):
    """Write reduced mode records and demand envelopes. [REF docs/validation/CHS406_FVD.md]"""
    from components.sections import damper_sizing as margins
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions

    root, study = Path(root), Path(study)
    target = study / "FVD"
    waves, motions = _paired(_linked_motions(load_case(root / "M0")))
    bases, trace, rows, devices = {}, [], [], []
    for name in chs406.PRIORITY:
        result = _screen(study / "FVD_Work" / name, waves, motions)
        b, row = _verified(study, name)
        bases[name] = b
        trace.append(row)
        rows.extend(result["records"])
        devices.extend(_envelope(b["links"], result["legs"]))
    require(len(rows) == 208 and len(devices) == 80, "incomplete sizing")
    checks = list(_step_checks(bases, rows, waves))
    demands = sizing.demands(rows)
    for item in demands:
        own = [r for r in devices if r["layout"] == item["layout"]]
        require(len(own) == item["legs"], "device count")
        for key in ("design_force_kN", "design_stroke_mm"):
            np.testing.assert_allclose(item[key], max(r[key] for r in own), rtol=1e-10)
        item.update(
            alpha=CARD["alpha"],
            K_kN_m=CARD["K"],
            assumed_force_kN=margins.FORCE_LIMIT,
            assumed_stroke_mm=margins.STROKE_LIMIT,
            scope="Reduced elastic sizing only",
        )
    save(target / "Modes.csv", trace)
    save(target / "Step_check.csv", checks)
    save(target / "Motions.csv", motions)
    save(target / "Records.csv", rows)
    save(target / "Devices.csv", devices)
    save(target / "Comparisons.csv", _comparisons(rows, bases))
    save(target / "Demands.csv", demands)
    return demands


if __name__ == "__main__":
    import sys

    args = [Path(arg).resolve() for arg in sys.argv[1:3]]
    if len(sys.argv) == 4:
        modal_basis(*args, sys.argv[3])
    else:
        print(build(*args))
