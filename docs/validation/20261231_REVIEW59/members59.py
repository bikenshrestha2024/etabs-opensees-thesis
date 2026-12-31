"""[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]
Offline, read-only T3 member audit. From repository root, pass a fresh output directory.

Use the archived Review 49 section methods and T1 interaction routines. No solver.
The M2, M5 and M6 manifest deliberately excludes partial runs. The archive of run files
must be available under ../outputs/OutriggerBeams/T3/Critical/Runs.
"""

import argparse
from collections import Counter, defaultdict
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

# Event, original start time, accepted states, steel legs, devices, Finished.json fingerprint.
CASES = {
    "M2": (
        "Kocaeli",
        2.125,
        3096,
        0,
        20,
        "19db91ab65ecb01ef21e24704f93ee25c5a88d8cf0b5a67de9b953f0d9aafb82",
    ),
    "M5": (
        "Gorkha",
        41.785,
        3117,
        112,
        0,
        "272f4f3782dc8f725bd36923ae4bd20529571d2603d78677182856d151eff0b1",
    ),
    "M6": (
        "Gorkha",
        41.785,
        3135,
        72,
        40,
        "30b309b8106f7cdb62b155af7df1ab341b414b0fac05798657d0cdbc1a510635",
    ),
}
PINS = {
    "M2": {
        "Column_Axial_History.csv": "7cc3228666ae32617d3f6db5783fd6c79986b027570631d2245c2315c1aabdfa",
        "Member_States.csv": "540a330d68a26413dcb32e7c62024287da437a7cb7136e7d95d13d099a93adde",
        "Member_History_Index.json": "b8f92e0b23431e5e43d4950417932ee3a56bf4e211997c2acf55c20278f9929c",
        "Full_Recorder_Index.json": "c5bb6f0a74b792735bc11836c61793c14a88fa7945d09ce4e4c018016305b68f",
        "Concurrent_Final_Frame_Actions.csv": "a481a48bbd843c52341e1620cbaf6c0d29a6263beed44d1a525db1da5f9a8599",
        "Buckling_Braces.json": "03d4823a01ccd3e99ed8f39b8e375e064d116bea3665a308a9c1b5308db4f542",
        "Energy_Balance.json": "b64c93cd6555154c4fdce79a88385a324ce2b84dbd1944a343703eed2489cd6b",
        "Device_Demand_Summary.csv": "f89a081fdd5c73807ee8837e56c1c97aa27605d029f63164be2cf1bf913e5158",
        "Device_Accepted_Step_History.csv": "a7f3adf6e538e381713eab8399a43806f911d01c3119efd1bb952c68675f0b8c",
    },
    "M5": {
        "Brace_History.csv": "ed95ef8f7ad13dc1537c8d4407d71430b4365d9c303187afc53a666f8aa11116",
        "Column_Axial_History.csv": "0fba74fb6537ecaf24c9db57ff44d4f13f35b828766a567dca875a6304ec971c",
        "Member_States.csv": "77fb40b4f2ce19de569e69fb76ac57185ace3c281d62b0c8ab85ce3ab32fab59",
        "Member_History_Index.json": "601a22073792ffebbcce10faee0d98dbb0dac8dbde6e3f89bf2e83b0cfada25f",
        "Full_Recorder_Index.json": "badbc4a6fbd147295bf983d513f5edcce4eba3c175fa265f1a2810ddab831500",
        "Concurrent_Final_Frame_Actions.csv": "a89e829a7b79c4c01463ab5f05ab70dc646083ca1629fc527e6d54fbe4f877e5",
        "Buckling_Braces.json": "8894f2e8855da28b7e9158a7fc2a4429c0f6e253d4eb0a50adc83dd0c2015a3f",
        "Energy_Balance.json": "bf6f3a881d867bed59e952e51e9647013aa41a7185825f2cdfcdba09fdaab0c3",
    },
    "M6": {
        "Brace_History.csv": "f873d412e51b1f6d7a88c03b28175794f4c5755111bc1d14f8f1f18f33f47bb4",
        "Column_Axial_History.csv": "5765648179f06c1605193e835418eabab0f32bb2af93be09ab18c31fb7e8b20e",
        "Member_States.csv": "d5c47c54335b358ee01ca892a0179f0c17fe9117e05de6884268165593fa05a1",
        "Member_History_Index.json": "5c2a481b640a8a927b9790d56dbfff663aa8ef66c4d2c6318f51ba34b1adfb3a",
        "Full_Recorder_Index.json": "38d047ae9312fc2b1ea4c6a86ac7610c6d4ad621fdf884f58dce6cb487f118a1",
        "Concurrent_Final_Frame_Actions.csv": "784f59c88d088aaf44a57f9e7212b6e0cc97be9d054f5a424cc79344f1b53ae0",
        "Buckling_Braces.json": "15c0a23b291ccdc54921b8c4789bfa32dd7f94acf59b3ab549ec705b4d47ecab",
        "Energy_Balance.json": "0528f1d3ce41dcffe392ee486634889a5cc7cc5512e42c4a3e4d86f28318c7e7",
        "Device_Demand_Summary.csv": "aedb8b8a22d97fe3144674c80bd7b5dea44137ba246ecde44ea2c73210c98ce2",
        "Device_Accepted_Step_History.csv": "7605bbc968fd3898544f6dd6fde3eb9d7e988b78211d847e8895ef963db760b2",
    },
}


def write(path, job, rows):
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
    b = io.StringIO(newline="")
    w = csv.DictWriter(b, fieldnames=["job", *rows[0].keys()], lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({"job": job, **row})
    data = b.getvalue().encode()
    if path.exists():
        assert data == path.read_bytes(), path
    else:
        with path.open("xb") as f:
            f.write(data)


def devices(data, card, clock, start, expected):
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
    assert len(card["devices"]) == expected
    if not expected:
        assert not (data / "Device_Accepted_Step_History.csv").exists()
        assert not (data / "Device_Demand_Summary.csv").exists()
        assert r.read(data / "Energy_Balance.json")["final"]["device_kJ"] == 0
        return [], []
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
        assert (
            np.isclose(K, 362478.46104403114)
            and cd == 5200
            and a == 0.4
            and dev["storey"] in (13, 25)
        )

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
    assert len(result) == expected and Counter(x["storey"] for x in result) == (
        {13: 20} if expected == 20 else {13: 20, 25: 20}
    )
    return result, legs


def braces(data, run, aligned, clock, start, expected):
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
    if not expected:
        assert not r.read(data / r.rt.BRACES)["braces"]
        assert not (data / "Brace_History.csv").exists()
        assert not any(g["category"] == "BRACE" for g in run["members"].index["groups"])
        return [], []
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
    assert len(result) == len(limits) == expected
    assert Counter(int(x["storey"]) for x in result) == {
        13: expected // 2,
        25: expected // 2,
    }
    return result, legs


def receivers(model, legs, clock, start):
    # Actual endpoints matter because REPLACE moves the two FVD legs off the host-brace nodes.
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
    nodes = model["nodes"]
    by_node, pairs = defaultdict(list), defaultdict(list)
    for f in model["frames"]:
        if f["category"] == "BEAM":
            for n in f["nodes"]:
                by_node[n].append(f["object"])
    for kind, source, ends, force in legs:
        base, apex = sorted(ends, key=lambda n: nodes[str(n)][2])
        vec = np.subtract(nodes[str(apex)], nodes[str(base)])
        assert vec[2] > 0 and round(nodes[str(apex)][2], 5) in (51.8, 99.6)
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
            storey={51.8: 13, 99.6: 25}[round(nodes[str(node)][2], 5)],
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
    assert len(result) * 2 == len(legs)
    return result


def beams(run, aligned, apex, start):
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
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
            assert row["storey"] == apex[name]["storey"]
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


def audit(layout, destination):
    """[REF docs/source/docs/validation/20261231_REVIEW59/members59.py.md]"""
    event, start, count, n_braces, n_devices, pin = CASES[layout]
    run_name = f"{layout}_{event}_XY_ULS_1"
    job = "OutriggerBeamsT3_" + run_name
    target = out / "OutriggerBeams/T3/Critical/Runs" / job
    end = r.read(target / "Finished.json", pin)
    identity = r.read(target / "Identity.json", end["identity_sha256"])
    assert identity["job"]["id"] == job and end["run"] == run_name
    assert end["cuts"]["states"] == count and end["cuts"]["peak_matches"] == 375
    assert end["gate"]["accepted_channels_finite"] and end["gate"]["time_monotonic"]
    assert end["gate"]["status"] == "TRUNCATED_DIAGNOSTIC"
    folder = target / end["run"]
    assert not any(
        (p / f).exists()
        for p in (folder, target)
        for f in ("Failed.json", "Error.json")
    )
    r.sha(folder / "Completed.json", end["completed_sha256"])
    card = r.read(folder / "Inputs.json", identity["binding"]["inputs_sha256"])
    assert card["plan"] == identity["job"]["plan"]
    plan = card["plan"]
    assert [
        plan[k]
        for k in (
            "event",
            "orientation",
            "limit_state",
            "peak_part",
            "duration_s",
            "start_s",
            "tolerance",
        )
    ] == [event, "XY", "ULS", 1, 7.5, start, 1.0e-7]
    print(job)
    data = folder / "NONLINEAR_RC/XY"
    for name, digest in PINS[layout].items():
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
    assert len(clock) == end["gate"]["accepted_states"] == count and samples == 376
    assert clock[0] == 0 and clock[-1] == 7.5 and np.all(np.diff(clock) > 0)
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
    devices_out, fvd = devices(data, card, clock, start, n_devices)
    braces_out, steel = braces(data, run, aligned, clock, start, n_braces)
    apex = receivers(model, steel + fvd, clock, start)
    beam_out = beams(run, aligned, apex, start)
    assert not any("joint" in x.lower() for x in run["index"]["histories"])
    print(
        "Number of PMM flags, affected ends, affected columns",
        len(flags),
        sum(x["above"] > 0 for x in ends),
        len({x["column"] for x in flags}),
    )
    energy = r.read(data / "Energy_Balance.json")
    assert energy["max_relative_error"] <= energy["tolerance"]
    assert energy["final"]["time_s"] == 7.5
    assert len(apex) == (10 if layout == "M2" else 56)
    assert sum(x["type"] == "FVD" for x in apex.values()) == n_devices // 2
    coverage = dict(
        states=count,
        matched_samples=samples,
        unsampled=count - samples,
        beam_segments=sum(x["segments"] for x in beam_out),
        beams=len(beam_out),
        beam_yield_flags=sum(x["yielded"] > 0 for x in beam_out),
        receiver_count=len(apex),
        columns=len(states),
        pmm_points=len(ends) * samples,
        pmm_flags=len(flags),
        pmm_ends=sum(x["above"] > 0 for x in ends),
        pmm_columns=len({x["column"] for x in flags}),
        dynamic_joint_history="UNAVAILABLE",
        braces=n_braces,
        devices=n_devices,
        work_sign="UNVERIFIED" if devices_out else "ABSENT",
        closure_error=energy["max_relative_error"],
    )
    fractions = []
    for level in [13, 25, "all"]:
        group = [x for x in braces_out if level == "all" or int(x["storey"]) == level]
        if not group:
            continue
        for basis in ["nominal", "design"]:
            for threshold in [0.95, 1.0]:
                c = {
                    x["brace"] for x in group if x[basis + "_compression"] >= threshold
                }
                t = {x["brace"] for x in group if x[basis + "_tension"] >= threshold}
                fractions.append(
                    dict(
                        storey=level,
                        basis=basis,
                        threshold=threshold,
                        members=len(group),
                        compression=len(c),
                        tension=len(t),
                        both=len(c & t),
                        either=len(c | t),
                    )
                )
    print(
        "Brace counts at or above 95% and 100%",
        [x for x in fractions if x["storey"] == "all"],
    )
    destination.mkdir(parents=True, exist_ok=True)
    for name, rows, keys in [
        ("Coverage", [coverage], []),
        ("BraceCounts", fractions, []),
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
        if not rows:
            continue
        for k in keys:
            obj = max(rows, key=lambda x: x[k])
            print(name, k, next(iter(obj.values())), obj[k])
        write(destination / f"{layout}{name}59.csv", job, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    dest.mkdir(parents=True, exist_ok=True)
    r.prepare(out)
    for layout in CASES:
        audit(layout, dest / layout)
