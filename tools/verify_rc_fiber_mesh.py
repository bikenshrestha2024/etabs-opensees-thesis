"""Cyclic biaxial check of the RC fibre meshes against a fine mesh.

[REF docs/source/tools/verify_rc_fiber_mesh.py.md]
[REF OpenSees 'section Fiber', 'patch rect' and 'zeroLengthSection' commands]

Each RC section of ``components/sections/definitions.py`` is bent about its y axis, at 45 degrees and about its z axis with
growing cycles under constant axial load. The table compares every mesh with a fine one: initial stiffness, peak moment, the
whole moment history and the energy. It checks the numerical mesh only, not the materials or the reinforcement.

    python tools/verify_rc_fiber_mesh.py --output docs/validation/nltha_sensitivity/RC_Section_Fibre_Mesh.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.sections import definitions  # noqa: E402

FINE = (40, 4)  # core fibres per side, cover layers
MESHES = (("REFERENCE", None), ("EFFICIENT", None), ("16 core, 2 cover", (16, 2)), ("10 core, 1 cover", (10, 1)),
          ("8 core, 1 cover", (8, 1)), ("6 core, 1 cover", (6, 1)))
CYCLES = (0.5, 1.0, 2.0, 4.0)  # curvature amplitudes in units of 2.1 e_y / smaller side


def concrete_fibres(core, cover):
    """Number of concrete fibres of one section. [REF components/sections/definitions.py _define_rc]"""
    return core ** 2 + 6 * core * cover


def curvature_path(q, points=40):
    """Curvature history (1/m) of the cycles. [REF docs/source/tools/verify_rc_fiber_mesh.py.md]"""
    path = [0.0]
    for amplitude in CYCLES:
        for target in (amplitude, -amplitude, 0.0):
            start = path[-1]
            count = max(4, round(points * abs(target - start) / 2.0 / max(1.0, amplitude / 2.0)))
            path += list(start + (target - start) * np.arange(1, count + 1) / count)
    yield_curvature = 2.1 * (q["fy_rebar_mpa"] / q["E0_mpa"]) / (min(q["width_mm"], q["depth_mm"]) / 1e3)
    return np.array(path) * yield_curvature


def bend(ops, key, mesh, axial_ratio, angle):
    """(steps, 2) curvature and moment about the bending axis under a constant axial load ratio N / (f_c A).

    [REF docs/source/tools/verify_rc_fiber_mesh.py.md]
    """
    q = definitions.RC_SECTION_CONFIG[key]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    section = definitions._define_rc(ops, key, material_parameters=dict(core_fibers=mesh[0], cover_fibers=mesh[1]))
    for node, fixity in ((1, (1, 1, 1, 1, 1, 1)), (2, (0, 1, 1, 1, 0, 0))):
        ops.node(node, 0.0, 0.0, 0.0)
        ops.fix(node, *fixity)
    ops.element("zeroLengthSection", 1, 1, 2, section["section_tag"], "-orient", 1, 0, 0, 0, 1, 0)

    def analysis(step, tolerance):
        ops.wipeAnalysis()
        ops.constraints("Transformation")
        ops.numberer("Plain")
        ops.system("UmfPack")
        ops.test("NormDispIncr", tolerance, 60, 0)
        ops.algorithm("Newton")
        ops.integrator("LoadControl", step)
        ops.analysis("Static")
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, -axial_ratio * q["cover_fc_mpa"] * q["width_mm"] * q["depth_mm"] / 1e3, 0.0, 0.0, 0.0, 0.0, 0.0)
    analysis(0.1, 1e-10)
    if ops.analyze(10):
        raise RuntimeError(f"{key}: the axial load did not converge")
    ops.loadConst("-time", 0.0)
    path = curvature_path(q)
    ops.timeSeries("Path", 2, "-dt", 1.0, "-values", *path.tolist())
    ops.pattern("Plain", 2, 2)
    ops.sp(2, 5, math.cos(angle))
    ops.sp(2, 6, math.sin(angle))
    analysis(1.0, 1e-8)
    moment = []
    for i in range(1, len(path)):
        if ops.analyze(1):
            raise RuntimeError(f"{key} mesh {mesh}: step {i} did not converge")
        force = ops.eleResponse(1, "section", "force")
        moment.append(force[2] * math.cos(angle) + force[1] * math.sin(angle))
    ops.wipe()
    return np.column_stack([path[1:], moment])


def compare(keys=None, meshes=MESHES):
    """One row per section, axial load, direction and mesh with the differences from the fine mesh in percent.

    [REF docs/source/tools/verify_rc_fiber_mesh.py.md]
    """
    import openseespy.opensees as ops
    rows = []
    for key in keys or definitions.RC_SECTION_CONFIG:
        standard = tuple(definitions.RC_SECTION_CONFIG[key][k] for k in ("core_fibers", "cover_fibers"))
        for axial in (0.0,) if "BEAM" in key else (0.1, 0.3):
            for degrees in (0, 45, 90):
                fine = bend(ops, key, FINE, axial, math.radians(degrees))
                peak, energy = np.abs(fine[:, 1]).max(), np.trapezoid(fine[:, 1], fine[:, 0])
                for label, mesh in meshes:
                    if mesh is None:
                        named = definitions.rc_fiber_mesh(label)
                        mesh = (named.get("core_fibers", standard[0]), named.get("cover_fibers", standard[1]))
                    tick = time.perf_counter()
                    run = bend(ops, key, mesh, axial, math.radians(degrees))
                    error = run[:, 1] - fine[:, 1]
                    rows.append(dict(
                        section=key, axial_load_ratio=axial, bending_axis_deg=degrees, mesh=label, core_fibres_per_side=mesh[0],
                        cover_layers=mesh[1], concrete_fibres=concrete_fibres(*mesh),
                        initial_stiffness_percent=100 * (run[3, 1] / fine[3, 1] - 1), peak_moment_percent=100 * (np.abs(run[:, 1]).max() / peak - 1),
                        rms_moment_percent=100 * float(np.sqrt(np.mean(error ** 2))) / peak, largest_moment_percent=100 * np.abs(error).max() / peak,
                        energy_percent=100 * (np.trapezoid(run[:, 1], run[:, 0]) / energy - 1), time_s=time.perf_counter() - tick))
    return rows


def main(argv=None):
    """Write the comparison and print the worst case of every mesh. [REF docs/source/tools/verify_rc_fiber_mesh.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args(argv)
    rows = compare()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    with options.output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: f"{v:.5g}" if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    for label, _ in MESHES:
        part = [r for r in rows if r["mesh"] == label]
        worst = {k: max((r[k] for r in part), key=abs) for k in part[0] if k.endswith("_percent")}
        print(f"{label:18s}{part[0]['concrete_fibres']:6d} fibres  " + "  ".join(f"{k[:-8]} {v:+.2f} %" for k, v in worst.items()))
    return rows


if __name__ == "__main__":
    main()
