"""Separate the two Maxwell legs from the motion exciting them, kN, m, s.

[REF apex_compatibility.py.md] Run alone in the private One_Metre folder.
The three-point rig clears its entire OpenSees domain.
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np

from . import inverted_design as design
from . import layout_screen as s
from . import suite_devices
from .layout_screen import read, require, sha
from .m6_joint_trial import GRAVITY_BASIS

NODES = (1204, 1208, 4860)
TAGS = (105009, 105010)
X, Z = 3.0 / design.LENGTH, 3.8 / design.LENGTH
DIV = 32
DT = 0.01 / DIV
TICKS = 700 * DIV + 1


def split(q):
    """Return relative apex Z, relative apex X and half the foot Z difference."""
    require(
        q.shape[1:] == (3, 2) and len(q) and np.isfinite(q).all(), "Invalid work point"
    )
    require(
        abs(q[:, 0, 0] - q[:, 1, 0]).max() < 1e-9, "Unexpected diaphragm X difference"
    )
    dz = q[:, 2, 1, None] - q[:, :2, 1]
    return np.column_stack(
        (dz.mean(1), q[:, 2, 0] - q[:, :2, 0].mean(1), (dz[:, 0] - dz[:, 1]) / 2)
    )


def project(parts):
    common = parts[:, 0] * Z
    anti = parts[:, 1] * X + parts[:, 2] * Z
    return np.column_stack((common + anti, common - anti))


def fixed_feet(legs):
    """Invert the projections only for a cut with both lower nodes fixed."""
    q = np.zeros((len(legs), 3, 2))
    q[:, 2, 0] = (legs[:, 0] - legs[:, 1]) / (2 * X)
    q[:, 2, 1] = legs.mean(1) / Z
    return q


def vertical(force):
    """Signed applied action on the apex, opposite to link resistance."""
    return -Z * force.sum(1)


def swap(a, b, columns):
    out = a.copy()
    out[:, columns] = b[:, columns]
    return out


def maxwell(u, v):
    """Independent solver from zero force, using the full velocity histories."""
    return np.column_stack(
        [
            suite_devices.replay(rate, disp, DT, design.COMMON, s.K, 2, True)
            for disp, rate in zip(project(u).T, project(v).T, strict=True)
        ]
    )


def rig(op, xyz, u, v, dt, device):
    """Impose three X/Z histories, retain only an unloaded transverse equation."""
    op.wipe()
    op.model("basic", "-ndm", 3, "-ndf", 6)
    try:
        for n, p in zip(NODES, xyz, strict=True):
            op.node(n, *p.tolist())
            op.fix(n, 0, int(n != 4860), 0, 1, 1, 1)
        op.mass(4860, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0)
        for tag, foot in zip(TAGS, NODES[:2], strict=True):
            op.uniaxialMaterial(
                "ViscousDamper", tag, device["K"], device["Cd"], device["alpha"]
            )
            op.element("twoNodeLink", tag, foot, 4860, "-mat", tag, "-dir", 1)
        op.pattern("MultipleSupport", 1)
        for i, n in enumerate(NODES):
            for j, dof in enumerate((1, 3)):
                tag = 10 * i + 3 * j + 1
                for series, values in enumerate((u[:, i, j], v[:, i, j]), tag):
                    op.timeSeries(
                        "Path",
                        series,
                        "-dt",
                        dt,
                        "-values",
                        *values.tolist(),
                        "-useLast",
                    )
                op.groundMotion(tag, "Plain", "-disp", tag, "-vel", tag + 1)
                op.imposedMotion(n, dof, tag)
        op.constraints("Transformation")
        op.numberer("RCM")
        op.system("UmfPack")
        op.test("NormDispIncr", 1e-12, 5)
        op.algorithm("Newton")
        op.integrator("Newmark", 0.5, 0.25)
        op.analysis("Transient")
        out = np.zeros((len(u), 2))
        dv = np.zeros_like(v)
        du = np.zeros_like(u)
        fz = np.zeros(len(u))
        for k in range(1, len(u)):
            require(op.analyze(1, dt) == 0, f"Link replay failed at {k}")
            for i, n in enumerate(NODES):
                dv[k, i] = op.nodeVel(n)[:3:2]
                du[k, i] = op.nodeDisp(n)[:3:2]
            out[k] = [op.eleResponse(tag, "basicForce")[0] for tag in TAGS]
            fz[k] = -sum(op.eleForce(tag)[8] for tag in TAGS)
        require(
            abs(op.getTime() - (len(u) - 1) * dt) < 1e-9
            and abs(du - u).max() < 1e-10
            and abs(dv - v).max() < 1e-8
            and op.nodeDisp(4860, 2) == 0,
            f"Imposed paths differ {abs(du - u).max()}, {abs(dv - v).max()}",
        )
        return out, fz
    finally:
        op.wipe()


def inputs(one, root):
    source = one / "Layouts_Study/Diagonal/Apex"
    schedule = design.schedule("M6", one)
    stamp = sha(design.study(one, "M6") / "Selected/M6.json")
    report = read(root / "Common_cut.json")
    modes, links = s.basis(source, "M6")
    modes["axial"] = modes["Inverted"]
    idx = [[r["tag"] for r in links].index(tag) for tag in TAGS]
    require(
        report["schedule"] == stamp
        and report["group"] == "Corrected"
        and report["live_factor"] == 0.30
        and report["through_s"] == 7
        and report["model"] == schedule["model_sha256"]
        and report["device"] == {"Cd": design.COMMON, "K": s.K, "alpha": 0.4}
        and all(
            schedule["links"][i]["nodes"] == [n, 4860]
            and schedule["links"][i]["parameters"] == report["device"]
            for i, n in zip(idx, NODES[:2], strict=True)
        ),
        "Wrong cut or device schedule",
    )
    meta = read(root / "Interface/Verified.json")
    path = root / "Interface/Shapes.npz"
    signs = np.asarray(meta["to_reference_sign"])
    require(
        sha(path) == meta["shape_sha256"]
        and signs.shape == (96,)
        and (abs(signs) == 1).all()
        and meta["modal_sha256"] == sha(source / "Bases/M6/Modes.npz"),
        "Wrong shape or basis",
    )
    with np.load(path, allow_pickle=False) as data:
        ids = data["node_id"].tolist()
        require(len(set(ids)) == len(ids) == meta["nodes"], "Duplicate nodes")
        pick = [ids.index(n) for n in NODES]
        xyz = data["xyz"][pick]
        phi = data["phi"][pick, :, :3][:, :, [0, 2]] * signs[None, :, None]
    require(
        np.allclose(xyz, [[0, 6, 45.6], [6, 6, 45.6], [3, 6, 49.4]], atol=1e-9, rtol=0)
        and np.allclose(
            project(split(phi.transpose(1, 0, 2))),
            modes["axial"][idx].T,
            rtol=1e-6,
            atol=1e-9,
        ),
        "Direction or nodal basis mismatch",
    )
    return source, report, modes, idx, xyz, phi


def modal(source, motion, modes, idx, phi, folder):
    # Same linearly interpolated accelerogram as layout_kernel. Record each internal step.
    require(motion.dt_s == 0.01 and motion.duration_s == 40.94, "Changed record grid")
    meta = read(folder / "Complete.json")
    require(
        meta["identity"] == s.identity(source, "M6", motion)
        and meta["candidate"] == "Inverted"
        and meta["cd"] == design.COMMON
        and sha(folder / "History.npz") == meta["artifacts"]["History.npz"],
        "Wrong archived modal case",
    )
    ag = np.column_stack(
        [
            np.interp(np.arange(TICKS) / DIV, np.arange(701), a[:701])
            for a in (motion.x_m_s2, motion.y_m_s2)
        ]
    )
    _, res = s.solve(modes, ag, DT, np.full(40, float(design.COMMON)), DT)
    h = res[0]
    q = [np.einsum("tk,nkj->tnj", h[:, i : i + 96], phi) for i in (0, 96)]
    f = h[:, 192:][:, idx]
    with np.load(folder / "History.npz", allow_pickle=False) as old:
        require(
            np.allclose(old["time_s"][:701], np.arange(701) / 100, atol=1e-9, rtol=0),
            "Changed modal clock",
        )
        delta = abs(old["force_kN"][:701, idx] - f[::DIV]).max()
    return (*q, f), meta, float(delta)


def local(folder, report, axis, reference):
    case = report["cases"][folder.name]
    d = read(folder / "Damping.json")
    r = read(folder / "Report.json")
    require(
        case["retries"] == 0
        and case["states"] == TICKS
        and all(
            sha(folder / name) == case["hashes"][name]
            for name in ("History.csv", "Report.json", "Damping.json")
        )
        and d["active_fvd_tags"] == list(TAGS)
        and d["preload_basis"] == GRAVITY_BASIS
        and d["preload_model"] == report["model"]
        and d["endpoints"] == {"105009": [1204, 4860], "105010": [1208, 4860]}
        and d["device"] == report["device"]
        and d["selection"] == report["schedule"]
        and r["input"]["identity"] == reference["identity"]
        and r["input"]["response_sha256"] == reference["artifacts"]["Response.csv"]
        and r["axis"] == axis
        and r["through_s"] == 7
        and r["dt_s"] == DT
        and r["complete"]
        and r["balanced"]
        and r["sha256"] == case["hashes"]["History.csv"],
        "Invalid local case",
    )
    labels = ["t", "dx_mm", "apex_Fz_kN"] + [
        f"link{tag}_{key}" for key in ("mm", "mps", "kN") for tag in TAGS
    ]
    with (folder / "History.csv").open(newline="") as file:
        data = np.array(
            [[float(row[k]) for k in labels] for row in csv.DictReader(file)]
        )
    require(
        data.shape == (TICKS, len(labels)) and np.isfinite(data).all(),
        "Missing cut samples",
    )
    u = fixed_feet((data[:, 3:5] - data[0, 3:5]) / 1000)
    v = fixed_feet(data[:, 5:7])
    f = data[:, 7:9]
    require(
        np.max(abs(data[:, 0] - np.arange(TICKS) * DT)) < 1e-9
        and np.max(abs(1000 * u[:, 2, 0] - data[:, 1])) < 1e-8
        and np.max(abs(vertical(f) - data[:, 2])) < 1e-8
        and np.max(abs(f[0])) == np.max(abs(v[0])) == 0,
        "Cut projection or clock",
    )
    return u, v, f


def comparison(op, xyz, states, device):
    summary = {}
    pieces = {}
    curves = {}
    for name, (u, v, f) in states.items():
        a, b = split(u), split(v)
        pieces[name] = a, b
        applied = vertical(f)
        test = maxwell(a, b)
        native, fz = rig(op, xyz, u, v, DT, device)
        require(abs(fz - vertical(native)).max() < 1e-8, "Wrong element end action")
        curves[name] = applied
        summary[name] = {
            "peak_abs_kN": float(abs(applied).max()),
            "peak_grid_kN": float(abs(applied[::DIV]).max()),
            "rk4_leg_error_kN": float(abs(test - f).max()),
            "rk4_apex_error_kN": float(abs(vertical(test) - applied).max()),
            "rig_leg_error_kN": float(abs(native - f).max()),
            "rig_apex_error_kN": float(abs(fz - applied).max()),
            "max_abs_vertical_mm": float(abs(a[:, 0]).max() * 1000),
        }
    for name, columns in {
        "vertical": (0,),
        "horizontal": (1,),
        "feet": (2,),
        "horizontal_and_feet": (1, 2),
        "vertical_and_feet": (0, 2),
        "vertical_and_horizontal": (0, 1),
    }.items():
        mixed = [
            swap(x, y, columns)
            for x, y in zip(pieces["local"], pieces["modal"], strict=True)
        ]
        curves["modal_" + name] = vertical(maxwell(*mixed))
    gap = curves["local"] - curves["modal"]
    # Keep the cut's X motion and impose the independently extracted Z at all three nodes.
    hybrid = [
        np.stack((a[:, :, 0], b[:, :, 1]), axis=2)
        for a, b in zip(states["local"][:2], states["modal"][:2], strict=True)
    ]
    pair, mixed_fz = rig(op, xyz, *hybrid, DT, device)
    require(abs(mixed_fz - vertical(pair)).max() < 1e-8, "Wrong mixed end action")
    curves["rig_modal_vertical_and_feet"] = mixed_fz

    def snapshot(k):
        return {
            "t_s": k * DT,
            "applied_kN": {name: float(curve[k]) for name, curve in curves.items()},
            "displacement_mm": {
                name: (a[k] * 1000).tolist() for name, (a, b) in pieces.items()
            },
            "velocity_mm_s": {
                name: (b[k] * 1000).tolist() for name, (a, b) in pieces.items()
            },
            "xz_mm": {
                name: (u[k] * 1000).tolist() for name, (u, v, f) in states.items()
            },
            "leg_kN": {name: f[k].tolist() for name, (u, v, f) in states.items()},
        }

    return {
        "checks": summary,
        "grid_peak_local": snapshot(int(abs(curves["local"][::DIV]).argmax()) * DIV),
        "grid_max_gap": snapshot(int(abs(gap[::DIV]).argmax()) * DIV),
        "grid_max_gap_kN": float(abs(gap[::DIV]).max()),
        "max_gap_kN": float(abs(gap).max()),
        "vertical_substitution_rig_vs_rk4_kN": float(
            abs(mixed_fz - curves["modal_vertical_and_feet"]).max()
        ),
        "max_difference_from_modal_kN": {
            k: float(abs(a - curves["modal"]).max()) for k, a in curves.items()
        },
    }


def run(one):
    """Check the registered Kobe pair in both assignments in a standalone process."""
    import openseespy.opensees as op

    root = one / "Joint_Review/Consistency/NodePhases"
    source, report, modes, idx, xyz, phi = inputs(one, root)
    result = {
        "scope": "Prescribed work point check only. No prediction of tower response or capacity.",
        "nodes": list(NODES),
        "tags": list(TAGS),
        "device": report["device"],
        "step_s": DT,
        "states": TICKS,
        "solver": op.version(),
        "solver_binary_sha256": sha(Path(sys.modules[op.wipe.__module__].__file__)),
        "replay_sha256": sha(Path(suite_devices.__file__)),
        "model": report["model"],
        "schedule": report["schedule"],
        "cut_sha256": sha(root / "Common_cut.json"),
        "interface_sha256": sha(root / "Interface/Verified.json"),
        "module_sha256": sha(Path(__file__)),
        "components": [
            "apex relative Z",
            "apex relative X",
            "half Z of 1208 minus 1204",
        ],
        "hybrids": "Replace named components of local motion with modal histories. Forces applied to node 4860, positive upward.",
        "cases": {},
    }
    for motion in s.load_suite(s.DEFAULT_RECORDS).values():
        if motion.event != "Kobe":
            continue
        axis = motion.orientation
        folder = design.study(one, "M6") / "M6" / ("M6_Kobe_" + axis)
        ref, receipt, delta = modal(source, motion, modes, idx, phi, folder)
        corrected = root.parent / "KobeReversal/Corrected" / f"{axis}_{DIV}"
        cut = local(corrected, report, axis, receipt)
        entry = comparison(op, xyz, {"modal": ref, "local": cut}, report["device"])
        entry.update(
            identity=receipt["identity"],
            cut_solver_sha256=read(corrected / "Report.json")["research_runtime"][
                "pyd_sha256"
            ],
            history_sha256=receipt["artifacts"]["History.npz"],
            saved_leg_difference_kN=delta,
        )
        result["cases"][axis] = entry
    require(set(result["cases"]) == {"XY", "YX"}, "Incomplete assignments")
    return result


if __name__ == "__main__":
    out = Path("Joint_Review/Consistency/NodePhases/Apex_compatibility.json")
    doc = run(Path.cwd())
    with out.open("x", encoding="utf8") as file:
        json.dump(doc, file, indent=2, allow_nan=False)
