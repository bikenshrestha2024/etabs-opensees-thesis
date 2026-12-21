"""Free beam midpoint under surrounding M6 tower motions. [REF interface_cut.py.md]"""

import argparse
import json
import math
import os
from pathlib import Path
from unittest.mock import patch

from . import damped_cut as damp
from . import interface_shapes as shapes
from . import kobe_joint_motion as motion
from . import m6_direct_trial as direct
from .m6_wall_audit import digest, require

i = motion.i
ROOT = shapes.ROOT.parent.parent / "KobeReversal"
APEX = 4860
FEET = (1204, 1208)


def boundaries(data):
    """Section cuts on both floors through column and wall continuations."""
    members = [e for e in data["frames"].values() if e["category"] == "COLUMN"]
    members.extend(data["shells"].values())
    nodes = {n for e in members for n in e["nodes"]}
    lower, upper = [
        sorted(n for n in nodes if abs(data["nodes"][n][2] - z) < i.joint.EPS)
        for z in (i.joint.LOW, i.joint.HIGH)
    ]
    require(
        len(lower) == len(upper) == 24
        and set(FEET) <= set(lower)
        and {1304, 1308} <= set(upper)
        and APEX not in nodes,
        "Changed interface",
    )
    return lower, upper


def paths_for(axis, nodes, count):
    import numpy as np

    from . import layout_screen as s
    from .inverted_design import COMMON

    root = shapes.ROOT
    ref = json.loads((root / "Verified.json").read_bytes())
    require(
        ref["shape_sha256"] == digest(root / "Shapes.npz")
        and ref["modal_sha256"] == digest(shapes.REFERENCE / "Modes.npz"),
        "Unverified modes",
    )
    modes, _ = s.basis(shapes.REFERENCE.parents[1], "M6")
    modes["axial"] = modes["Inverted"]
    record = next(
        m
        for m in s.load_suite(s.DEFAULT_RECORDS).values()
        if m.event == "Kobe" and m.orientation == axis
    )
    require(record.duration_s == 40.94 and record.dt_s == motion.DT, "Kobe inputs")
    ag = np.column_stack((record.x_m_s2[:4095], record.y_m_s2[:4095]))
    _, (state, u, *_) = s.solve(
        modes, ag, motion.DT, np.full(40, float(COMMON)), 0.00125
    )
    with np.load(root / "Shapes.npz") as f:
        ids = {n: j for j, n in enumerate(f["node_id"])}
        phi = f["phi"][[ids[n] for n in nodes], :, 2:5]
    q = state[: count + 3, :96] * np.asarray(ref["to_reference_sign"])
    values = np.einsum("tm,nmd->ndt", q, phi, optimize=True)
    require(np.isfinite(values).all() and not values[:, :, 0].any(), "Shape motion")
    paths = {
        (n, 3 + k): x.tolist()
        for n, seq in zip(nodes, values, strict=True)
        for k, x in enumerate(seq)
    }
    return paths, ref, u[: count + 1, 12, :2] - u[: count + 1, 11, :2]


def corrected_sample(row, op, upper):
    """Add the external interface reactions at previously free coordinates."""
    reactions = {n: op.nodeReaction(n, 3) for n in upper}
    row["upper_transfer_kN"] = math.fsum(reactions.values())
    row["balance_z_kN"] += row["upper_transfer_kN"]
    for n in set(i.joint.JOINTS).intersection(upper):
        row[f"n{n}_reaction_kN"] = reactions[n]
        row[f"n{n}_error_kN"] -= reactions[n]
    # These maxima exclude prescribed DOFs and include all other free DOFs.
    for group, unit in (("force", "kN"), ("moment", "kNm")):
        row["free_" + unit] = row[f"node_{group}_{unit}"]
    row["free_node"], row["free_dof"] = row["force_node"], row["force_dof"]
    for n in (*FEET, APEX, 1304, 1308):
        row[f"n{n}_uz_mm"] = 1000 * op.nodeDisp(n, 3)
        row[f"n{n}_vz_mps"] = op.nodeVel(n, 3)
    return row


def install(op, lower, upper, signals, dt):
    """Preserve initial gravity offsets. Leave the apex free in UZ, RX and RY."""
    op.wipeAnalysis()
    for n in lower:
        for dof in (3, 4, 5):
            op.remove("sp", n, dof)
    offsets = {key: op.nodeDisp(*key) for key in signals}
    for idx, (key, values) in enumerate(signals.items()):
        disp, vel, acc = motion.quintic(values)
        if offsets[key]:
            disp = [u + offsets[key] for u in disp]
        for t, seq in enumerate((disp, vel, acc), 1000 + 3 * idx):
            op.timeSeries("Path", t, "-dt", dt, "-values", *seq)
    op.pattern("MultipleSupport", 3)
    for idx, (n, dof) in enumerate(signals):
        tag = 1000 + 3 * idx
        op.groundMotion(tag, "Plain", "-disp", tag, "-vel", tag + 1, "-accel", tag + 2)
        op.imposedMotion(n, dof, tag)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test(i.eq.DUAL, i.eq.DX, i.eq.MIXED, i.eq.speed.CAP, 0)
    op.algorithm(*i.rec.METHODS["K3"])
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")
    return offsets


def run(axis, divisions, through, group, *, feet_only=False):
    runtime = i.wall_runtime.identity()
    out = ROOT / group / f"{axis}_{divisions}"
    require(
        runtime
        and not out.exists()
        and group.isalnum()
        and group.startswith("Motion")
        and axis in ("XY", "YX")
        and 0 < through <= 7,
        "Invalid interface case",
    )
    receipt = (
        Path("Fitted_Kobe/Verification")
        / runtime["pyd_sha256"]
        / "Adaptive_3/Cube"
        / axis
        / "Native_Assembly_And_Gravity.json"
    )
    op = i.joint.walls.native()
    data = i.eq.cube_inputs(
        i.joint.source(direct.DEST, Path(os.environ["KOBE_WORKER_REPO"]))
    )
    model = digest(direct.DEST / "XY/model/OpenSees_Complete_Model_Data_V118.json")
    params = damp.controls(receipt, model)
    selected, doc, folder = damp.inverted_case(data, Path.cwd(), model, common=True)
    lower, upper = boundaries(data)
    if feet_only:
        upper = []
    count = round(through / motion.DT)
    signals, ref, drift = paths_for(axis, lower + upper, count)
    x, y, provenance = motion.source(Path.cwd(), axis, selected=folder)
    require(
        provenance["identity"]["basis"] == doc["basis"]
        and all(
            abs(1000 * u[k] - drift[k, j]) < 1e-5
            for j, u in enumerate((x, y))
            for k in range(count + 1)
        ),
        "Changed motion",
    )
    params.update(
        schedule_sha256=digest(selected),
        model=model,
        basis=ref,
        axis=axis,
        lower=lower,
        upper=upper,
        preload=i.joint.GRAVITY_BASIS,
        driver=digest(Path(__file__)),
        apex=APEX,
        peak_boundary_error=0.0,
    )
    builder, setup, sample = i.assemble, motion.setup, i.sample
    offsets = {}

    def impose(api, top, paths, dt):
        require(set(upper) <= set(top), "Upper boundary")
        setup(api, top, paths, dt)
        offsets.update(install(api, lower, upper, signals, dt))

    def assemble(*args):
        result = builder(*args)
        _, cut, gravity, _ = result
        require(set(lower) == result[0][1] and not cut.fixed[APEX][2], "Changed base")
        for n in upper:
            cut.fixed[n] = (True,) * 6
        params["gravity_kN"] = math.fsum(v[2] for v in gravity.values())
        damp.assign(op, cut, params)
        return result

    def check(*args):
        row = damp.observe(sample, *args, inverted=True)
        k = round(row["t"] / motion.DT)
        if abs(k * motion.DT - row["t"]) < 1e-9:
            err = max(
                abs(op.nodeDisp(*key) - offsets[key] - v[k])
                for key, v in signals.items()
            )
            params["peak_boundary_error"] = max(params["peak_boundary_error"], err)
            require(err < 1e-8, "Prescribed DOF mismatch")
        return corrected_sample(row, op, upper)

    checks = i.eq.CHECKS + tuple(f"n{n}_error_kN" for n in i.joint.INVERTED_JOINTS)
    try:
        with (
            patch.object(i, "assemble", assemble),
            patch.object(i, "sample", check),
            patch.object(i.eq, "CHECKS", checks),
            patch.object(motion, "setup", impose),
            patch.object(motion, "source", lambda *_: (x, y, provenance)),
        ):
            result = damp.study.kobe(
                op,
                data,
                Path.cwd(),
                out,
                axis,
                divisions,
                through,
                0.0,
                "average",
                smooth=True,
            )
    finally:
        if out.is_dir():
            with (out / "Interface.json").open("x") as stream:
                json.dump(params, stream, allow_nan=False, indent=2)
    require(result["complete"] and result["balanced"], "Incomplete cut")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axis", choices=("XY", "YX"))
    parser.add_argument("divisions", type=int)
    parser.add_argument("group")
    parser.add_argument("--through", type=float, default=7.0)
    parser.add_argument("--feet-only", action="store_true")
    run(**vars(parser.parse_args()))
