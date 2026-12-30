"""[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]
Offline, read-only T3 member audit. From repository root, pass a fresh output directory.

Use the archived Review 49 section methods and T1 interaction routines. No solver.
The M4 manifest deliberately excludes partial runs. The archive of run files
must be available under ../outputs/OutriggerBeams/T3/Critical/Runs.
"""

import argparse
from collections import defaultdict
import csv
import io
import json
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Keep assertions enabled")
sys.dont_write_bytecode = True
for k in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
import numpy as np

repo = Path.cwd()
out = repo.parent / "outputs"
sys.path.insert(0, str(repo / "docs/validation/20261230_FVD_T1"))
import members as m
from members import r
from components.nonlinear_time_history import bar_pack
from components.sections import damper_sizing as ds

JOB = "OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1"
PINS = {
    "Brace_History.csv": "bb14ee8149d7c5a252552247f85c53f9cdc4e11760efb75e895fe30119f1f2d7",
    "Column_Axial_History.csv": "6049d49fd126fc5be3d9e2789a00e4d0d0949711af037abd66655ea4945366e0",
    "Member_States.csv": "bb5f97bf8c111d4709a33dd7624b97e3941674acfd95f66f803eb353217e00fb",
    "Member_History_Index.json": "54770c4fc53641004ae8bd365bcfca1d205dd2257fb9a049517c27324affc9be",
    "Full_Recorder_Index.json": "551494270d93a0e89b64c382a30266095192dac5d1d2f51bbb84f6c3fbccfea0",
    "Concurrent_Final_Frame_Actions.csv": "4beb9a2db710c4f90895749ce778bf76905c43c69e4fe02aa19155dbb8deb4de",
    "Buckling_Braces.json": "02ab18c052de8906c81ea5d77751a1cfe251aa156b87c9e2320e5913c4a66453",
    "Energy_Balance.json": "18d0f5ea676a2acf92517f645749cc918c9d723b5185f27b65fb40fb71f7c57b",
    "Device_Demand_Summary.csv": "08a6f095202e67d0c96e3e1e922201bef045fb5a26a1eec2e80359e35ad2fafe",
    "Device_Accepted_Step_History.csv": "e9344f4dc5d7b88111c20c0d4c8564d2907e70981c843401b1103ec70c57228c",
}


def write(path, rows):
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    b = io.StringIO(newline="")
    w = csv.DictWriter(b, fieldnames=["job", *rows[0].keys()], lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({"job": JOB, **row})
    data = b.getvalue().encode()
    if path.exists():
        assert data == path.read_bytes(), path
    else:
        with path.open("xb") as f:
            f.write(data)


def devices(data, card, clock, start):
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    saved = {
        int(x["element_tag"]): x for x in r.rows(data / "Device_Demand_Summary.csv")
    }
    histories = defaultdict(list)
    for row in r.rows(data / "Device_Accepted_Step_History.csv"):
        assert (row["sign_convention"], row["force_response_type"]) == (
            "UNVERIFIED",
            "basicForce",
        )
        assert row["device_kind"] == "FVD"
        histories[int(row["element_tag"])].append(row)
    assert set(saved) == set(histories) == {d["tag"] for d in card["devices"]}
    result, legs = [], []
    for dev in card["devices"]:
        tag, source = dev["tag"], dev["source_frame"]
        reads, prior = histories[tag], saved[tag]
        assert all(x["source_frame"] == source for x in reads)
        assert (
            prior["source_frame"] == source and prior["energy_sign_approved"] == "False"
        )
        t, u, v, f = np.array(
            [
                [
                    float(x[k])
                    for k in (
                        "time_s",
                        "relative_displacement_m",
                        "relative_velocity_m_s",
                        "signed_force_kN",
                    )
                ]
                for x in reads
            ]
        ).T
        np.testing.assert_allclose(t, clock, rtol=0, atol=1e-8)
        assert all(np.isfinite(x).all() for x in (u, v, f))
        params = dev["parameters"]
        K, cd, a = [params[x] for x in ("K", "Cd", "alpha")]
        assert K > 0 and cd == 5200 and a == 0.4 and dev["storey"] == 13

        # Terminal work by two independent trapezoidal quadratures. No forced sign flips.
        def integrate(x, y):
            return np.dot((y[1:] + y[:-1]) / 2, np.diff(x))

        power_work, loop_work = integrate(t, f * v), integrate(u, f)
        loss = integrate(t, abs(f) * (abs(f) / cd) ** (1 / a))
        change = (f[-1] ** 2 - f[0] ** 2) / (2 * K)
        residual = power_work - loss - change
        k, j = int(abs(f).argmax()), int(abs(u).argmax())
        peak, travel = abs(f[k]), 1000 * abs(u[j])
        np.testing.assert_allclose(
            [peak, travel / 1000, power_work, loop_work, loss, change, residual],
            [
                float(prior[x])
                for x in (
                    "peak_force_kN",
                    "peak_displacement_m",
                    "signed_force_velocity_work_kNm",
                    "signed_force_displacement_work_kNm",
                    "maxwell_dashpot_energy_estimate_kNm",
                    "maxwell_spring_energy_change_kNm",
                    "maxwell_energy_residual_kNm",
                )
            ],
            atol=1e-7,
            rtol=1e-8,
        )
        force = ds.design_force(peak, params)
        stroke = ds.SPEED_SCENARIO * travel + ds.ALLOWANCE
        result.append(
            dict(
                tag=tag,
                source=source,
                storey=dev["storey"],
                axis=dev["axis"],
                bay=dev["bay"],
                states=len(t),
                peak_kN=peak,
                force_record_s=start + t[k],
                terminal_mm=travel,
                travel_record_s=start + t[j],
                max_speed_m_s=max(abs(v)),
                with_margin_kN=force,
                force_use=force / ds.FORCE_LIMIT,
                with_margin_mm=stroke,
                stroke_use=stroke / ds.STROKE_LIMIT,
                work_Fv_kJ=power_work,
                work_Fdu_kJ=loop_work,
                dashpot_estimate_kJ=loss,
                spring_change_kJ=change,
                residual_kJ=residual,
                sign="UNVERIFIED",
            )
        )
        legs.append(("FVD", source, [dev["node_i"], dev["node_j"]], f))
    energy = r.read(data / "Energy_Balance.json")
    work = sum(x["work_Fv_kJ"] for x in result)
    loop = sum(x["work_Fdu_kJ"] for x in result)
    print("Device work, loop, balance", work, loop, energy["final"]["device_kJ"])
    np.testing.assert_allclose(loop, energy["final"]["device_kJ"], atol=1e-7, rtol=1e-9)
    assert energy["final"]["time_s"] == clock[-1]
    assert energy["max_relative_error"] <= energy["tolerance"]
    assert len(result) == 20
    return result, legs


def braces(data, run, aligned, clock, start):
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    table = r.rt._braces(run).rows
    limits = {x["source"]: x for x in r.read(data / r.rt.BRACES)["braces"]}
    ratios = {
        (b, check): demand / cap
        for check, _, b, demand, cap in r.rd.brace_deformations(run, table, aligned)
    }
    np.testing.assert_allclose(run["braces"]["time_s"], clock, rtol=0, atol=1e-8)
    result, legs = [], []
    for x in table:
        name = x["brace"]
        b = limits[name]
        assert b["chs_basis"] == "CHS_IS800_PIN_V1" and b["K"] == 1
        assert b["width_m"] == 0.4064 and b["wall_m"] == 0.020 and b["E_MPa"] == 200000
        f = run["braces"][f"B{name}_N_kN"]
        u = run["braces"][f"B{name}_extension_m"]
        assert np.isfinite(f).all() and np.isfinite(u).all()
        k, j = int(f.argmin()), int(f.argmax())
        assert -f[k] == x["compression_kN"] and f[j] == x["tension_kN"]
        result.append(
            dict(
                brace=name,
                storey=x["storey"],
                states=len(clock),
                compression_kN=-f[k],
                compression_record_s=start + clock[k],
                nominal_compression=x["compression_ratio"],
                design_compression=-f[k] / b["design_compression_kN"],
                tension_kN=f[j],
                tension_record_s=start + clock[j],
                nominal_tension=x["tension_ratio"],
                design_tension=f[j] / b["design_tension_kN"],
                shortening_mm=-1000 * u.min(),
                extension_mm=1000 * u.max(),
                post_buckling_use=ratios[name, "brace_shortening"],
                post_yield_use=ratios[name, "brace_extension"],
                fracture_ref=ratios[name, "brace_fracture"],
            )
        )
        legs.append(("Brace", name, b["ends"], f))
    assert len(result) == len(limits) == 36
    return result, legs


def receivers(model, legs, clock, start):
    # Actual endpoints matter because REPLACE moves the two FVD legs off the host-brace nodes.
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    nodes = model["nodes"]
    by_node, pairs = defaultdict(list), defaultdict(list)
    for f in model["frames"]:
        if f["category"] == "BEAM":
            for n in f["nodes"]:
                by_node[n].append(f["object"])
    for kind, source, ends, force in legs:
        base, apex = sorted(ends, key=lambda n: nodes[str(n)][2])
        vec = np.subtract(nodes[str(apex)], nodes[str(base)])
        assert vec[2] > 0 and np.isclose(nodes[str(apex)][2], 51.8)
        pairs[apex].append((kind, source, force, vec[2] / np.linalg.norm(vec)))
    result = {}
    for node, group in pairs.items():
        a, b = group
        beam, other = by_node[node]
        assert beam == other and beam not in result and a[0] == b[0]
        # Undeformed chord imbalance only. No fixed residual force or sign correction.
        projection = a[2] * a[3] + b[2] * b[3]
        k = int(abs(projection).argmax())
        result[beam] = dict(
            beam=beam,
            storey=13,
            type=a[0],
            node=node,
            leg_A=a[1],
            leg_B=b[1],
            record_s=start + clock[k],
            axial_A_kN=a[2][k],
            axial_B_kN=b[2][k],
            abs_vertical_proxy_kN=abs(projection[k]),
            direction="UNVERIFIED" if a[0] == "FVD" else "Tension positive",
        )
    assert len(result) == 28
    return result


def beams(run, aligned, apex, start):
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    names, labels, values = run["members"].group("BEAM")
    (tags,) = [
        x["tags"] for x in run["members"].index["groups"] if x["category"] == "BEAM"
    ]
    states = {int(x["element"]): x for x in run["states"] if x["category"] == "BEAM"}
    sizes = {r.rd.FRAME_TAG + i: b for b in aligned["beams"] for i in b["segments"]}
    concurrent = r.rd.beam_shear_torsion(run, aligned)
    assert len(concurrent) == len(tags) == 3300 and set(tags) == set(states)
    result = defaultdict(list)
    for i, (tag, name, line) in enumerate(zip(tags, names, concurrent, strict=True)):
        _, floor, obj, demand, cap = line
        s, size = states[tag], sizes[tag]
        assert name == obj == s["member"]
        w, d = size["width_mm"], size["depth_mm"]
        v1, v2, torque = (
            values[:, i, labels.index(key)].astype(float) for key in ("VY", "VZ", "T")
        )
        limit = r.rd.cracking_torque(w, d, size["fck_MPa"])
        equiv = np.hypot(v1, v2) + 1.6 * np.minimum(abs(torque), limit) / (w / 1000)
        k = int(equiv.argmax())
        np.testing.assert_allclose(equiv[k], demand, rtol=1e-9)
        result[name].append(
            dict(
                beam=name,
                storey=int(floor),
                receiver=apex.get(name, {}).get("type", "None"),
                critical_segment=tag,
                width_mm=w,
                depth_mm=d,
                shear_torsion_record_s=start + float(run["members"].time[k]),
                sampled_equivalent_kN=demand,
                limit_kN=cap,
                sampled_equivalent_use=demand / cap,
                shear_use=float(s["shear_kN"]) / cap,
                core_use=float(s["core_ratio"]),
                yield_ref=float(s["yield_ratio"]),
                yielded=int(s["state"] == "YIELDED"),
            )
        )
    rows = []
    for name, segments in result.items():
        peak = max(segments, key=lambda x: x["sampled_equivalent_use"])
        row = dict(
            peak, segments=len(segments), yielded=sum(x["yielded"] for x in segments)
        )
        for key in ("shear_use", "core_use", "yield_ref"):
            row[key] = max(x[key] for x in segments)
        if name in apex:
            assert row["storey"] == 13
            apex[name].update(
                {
                    k: row[k]
                    for k in (
                        "sampled_equivalent_use",
                        "shear_use",
                        "core_use",
                        "yield_ref",
                        "shear_torsion_record_s",
                    )
                }
            )
        rows.append(row)
    assert len(result) == 750 and set(apex) <= result.keys()
    return rows


def main(destination):
    """[REF docs/source/docs/validation/20261231_REVIEW58/members58.py.md]"""
    r.prepare(out)
    target = out / "OutriggerBeams/T3/Critical/Runs" / JOB
    end = r.read(
        target / "Finished.json",
        "46c390493337ce3e77cd9f4232c2dbe27aefbe9d30d1089a9fb7c515d1ef5d6e",
    )
    identity = r.read(target / "Identity.json", end["identity_sha256"])
    assert identity["job"]["id"] == JOB and end["run"] == "M4_Loma-Prieta_XY_ULS_1"
    folder = target / end["run"]
    assert not any(
        (p / f).exists()
        for p in (folder, target)
        for f in ("Failed.json", "Error.json")
    )
    r.sha(folder / "Completed.json", end["completed_sha256"])
    card = r.read(folder / "Inputs.json", identity["binding"]["inputs_sha256"])
    assert card["plan"] == identity["job"]["plan"]
    start = card["plan"]["start_s"]
    data = folder / "NONLINEAR_RC/XY"
    for name, digest in PINS.items():
        r.sha(data / name, digest)
    r.sha(data / "Member_History.f32", end["member_sha256"])
    design = r.read(
        folder / "Reinforcement_Design.json",
        identity["config"]["expected_reinforcement_sha256"],
    )
    model = r.read(
        data.parent / "isolated_model" / r.rt.MODEL, identity["job"]["model_sha256"]
    )
    run = r.result_book.load_run(folder)
    clock = np.loadtxt(
        data / "Column_Axial_History.csv", delimiter=",", skiprows=1, usecols=[0]
    )
    samples = len(run["members"].time)
    assert len(clock) == end["gate"]["accepted_states"] == 2262 and samples == 276
    assert clock[0] == 0 and clock[-1] == 5.5 and np.all(np.diff(clock) > 0)
    assert not run["index"]["unread_elements"] and run["index"]["samples"] == len(clock)
    ends, flags, _ = m._pmm(
        run, data, design, clock, start=start, samples=samples, alternatives=False
    )
    states = {x["member"]: x for x in run["states"] if x["category"] == "COLUMN"}
    assert len(states) == 450
    for x in ends:
        state = states[x["column"]]
        x.update(
            member_yield_reference=state["yield_ratio"],
            member_core_use=state["core_ratio"],
        )
    aligned = bar_pack.design_rows(design, bar_pack.linear_results(folder))
    devices_out, fvd = devices(data, card, clock, start)
    braces_out, steel = braces(data, run, aligned, clock, start)
    apex = receivers(model, steel + fvd, clock, start)
    beam_out = beams(run, aligned, apex, start)
    assert not any("joint" in x.lower() for x in run["index"]["histories"])
    print(
        "Number of PMM flags, affected ends, affected columns",
        len(flags),
        sum(x["above"] > 0 for x in ends),
        len({x["column"] for x in flags}),
    )
    for name, rows, keys in [
        ("Beam", beam_out, ["sampled_equivalent_use", "core_use", "yield_ref"]),
        (
            "Receiver",
            list(apex.values()),
            ["sampled_equivalent_use", "abs_vertical_proxy_kN"],
        ),
        ("Column", ends, ["ratio"]),
        ("ColumnFlags", flags, []),
        (
            "Brace",
            braces_out,
            [
                "nominal_compression",
                "nominal_tension",
                "design_compression",
                "design_tension",
                "post_buckling_use",
                "post_yield_use",
            ],
        ),
        ("Device", devices_out, ["peak_kN", "terminal_mm", "force_use", "stroke_use"]),
    ]:
        for k in keys:
            obj = max(rows, key=lambda x: x[k])
            print(name, k, next(iter(obj.values())), obj[k])
        write(destination / f"M4{name}58.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    dest.mkdir(parents=True, exist_ok=True)
    main(dest)
