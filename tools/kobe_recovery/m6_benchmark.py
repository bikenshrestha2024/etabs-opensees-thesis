"""Independent force-sign and Maxwell series check for the M6 research device."""

import json
import math
from pathlib import Path
from m6_live import read, sha, write
from m6_checks import selected


def verify(root):
    import paths  # Load the same registered paths and thread settings as the worker.
    import openseespy.opensees as ops
    from components.sections.devices import add_fvd_link, define_fvd_material
    from components.nonlinear_time_history.device_recording import (
        prepare_device_sampler,
    )

    if (
        paths.OUT.parent != root.parent
        and root != paths.OUT.parent / "M6_Edge_Kobe" / "Load_Path" / "SharedPair"
    ):
        raise ValueError("Wrong runtime")
    sizing = root / "Sizing"
    schedule = selected(sizing, read(sizing / "Plan.json"), sha)
    p = schedule["groups"]["C"]
    K, cd, alpha = (p[k] for k in ("K", "Cd", "alpha"))
    if any(
        (g["K"], g["Cd"], g["alpha"]) != (K, cd, alpha)
        for g in schedule["groups"].values()
    ):
        raise ValueError("Multiple device types need separate benchmarks")
    dt = 0.0025
    n = 800
    # One translating mass on an inclined two-node link, cyclic loading.
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0.0, 0.0, 0.0)
    ops.node(2, 6.0, 0.0, 3.8)
    ops.fix(1, *([1] * 6))
    ops.fix(2, 0, 1, 1, 1, 1, 1)
    ops.mass(2, 1500.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    define_fvd_material(ops, material_tag=17, K=K, Cd=cd, alpha=alpha)
    add_fvd_link(ops, element_tag=19, i_node=1, j_node=2, material_tag=17)
    sample = prepare_device_sampler(
        ops,
        dict(tag=19, kind="FVD", node_i=1, node_j=2, source_frame=19),
        {"1": [0.0, 0.0, 0.0], "2": [6.0, 0.0, 3.8]},
    )
    ops.timeSeries(
        "Path",
        1,
        "-dt",
        dt,
        "-values",
        *[1500 * math.sin(2 * math.pi * i * dt) for i in range(n + 2)],
    )
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ops.constraints("Plain")
    ops.numberer("Plain")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-12, 48)
    ops.algorithm("Newton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")

    def dashpot_speed(f):
        return math.copysign((abs(f) / cd) ** (1 / alpha), f)

    v0 = peak = piston = ref = max_error = max_mismatch = work = 0.0
    seen = set()
    for _ in range(n):
        if ops.analyze(1, dt):
            raise RuntimeError("Device check failed")
        row = sample()
        f = row["signed_force_kN"]
        seen.add(f > 0)
        u = row["relative_displacement_m"]
        v1 = row["relative_velocity_m_s"]
        if not (
            math.isfinite(f + u + v1)
            and abs(f * 6 / math.hypot(6, 3.8) - ops.eleForce(19)[6]) < 1e-7
        ):
            raise ValueError("Local force orientation or nonfinite response")
        # RK4 of piston velocity with linearly interpolated port velocity.
        h = dt / 16
        for j in range(16):

            def rate(t, w):
                return dashpot_speed(
                    K * (ref + h * (t * v0 + (v1 - v0) * t * t / 32) - w)
                )

            a = rate(j, piston)
            b = rate(j + 0.5, piston + 0.5 * h * a)
            c = rate(j + 0.5, piston + 0.5 * h * b)
            d = rate(j + 1, piston + h * c)
            piston += h * (a + 2 * b + 2 * c + d) / 6
        ref += dt * (v0 + v1) / 2
        v0 = v1
        peak = max(peak, abs(f))
        max_error = max(max_error, abs(f - K * (ref - piston)))
        max_mismatch = max(max_mismatch, abs(u - f / K - piston))
        work += dt * f * dashpot_speed(f)
    report = dict(
        opensees=ops.version(),
        steps=n,
        dt_s=dt,
        peak_kN=peak,
        max_force_difference_kN=max_error,
        max_stroke_difference_mm=1000 * max_mismatch,
        work_kJ=work,
        sign_reversal=len(seen) == 2,
        screen=sha(sizing / "Selected/Sizing.json"),
    )
    ops.wipe()
    print(report)
    if not (
        len(seen) == 2
        and work > 0
        and peak > 100
        and max_error / peak < 0.001
        and max_mismatch < 1.0e-5
    ):
        raise ValueError("Check Maxwell benchmark")
    write(root / "Maxwell_Check.json", json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent / "M6_Edge_Kobe")
