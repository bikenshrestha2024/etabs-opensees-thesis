"""[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]
Offline, read-only T3 member audit. From repository root, pass a fresh output directory.

Use the archived Review 49 section methods and T1 interaction routines. No solver.
The M1 and M3 manifest deliberately excludes partial runs. The archive of run files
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
import ctypes
from pathlib import Path
from ctypes import wintypes as wt


class Info(ctypes.Structure):
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""

    _fields_ = (
        [("cb", wt.DWORD)]
        + [
            (n, ctypes.c_size_t)
            for n in (
                "commit",
                "limit",
                "peak",
                "physical",
                "free",
                "cache",
                "ker",
                "paged",
                "nonpaged",
                "page",
            )
        ]
        + [(n, wt.DWORD) for n in ("handles", "processes", "threads")]
    )


def gate():
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
    if os.name != "nt":
        raise OSError("Check the Windows resource gate on the archived host")
    x = Info()
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(x), ctypes.sizeof(x)):
        raise RuntimeError("Resource information unavailable")
    values = [
        psutil.disk_usage(Path.cwd().anchor).free / 2**30,
        psutil.virtual_memory().available / 2**30,
        (x.limit - x.commit) * x.page / 2**30,
    ]
    print("Disk, RAM, free commit GiB:", values)
    if not all(v > m for v, m in zip(values, (25, 5, 7))):
        raise RuntimeError("Defer offline work")


gate()
import numpy as np

repo = Path.cwd()
out = repo.parent / "outputs"
sys.path.insert(0, str(repo / "docs/validation/20261230_FVD_T1"))
import members as m
from members import r
from components.nonlinear_time_history import bar_pack

# Event, original start time, accepted states, steel legs, devices, Finished.json fingerprint.
CASES = {
    "M1": (
        "Gorkha",
        41.785,
        3124,
        20,
        0,
        "ed173e5539f6d6e3404b074a6087f768bb0bebb75a963a106ade56f1f89b4914",
    ),
    "M3": (
        "Gorkha",
        41.785,
        3122,
        56,
        0,
        "4c16ab0e4a8dd7e12e7a90d00b04c02cdf67745569be779ed6dc2f5a3ae23d5f",
    ),
}
LINEAR = {
    "M1": "75e819b8dd1f3647038f7e0c572c092f944e2b59c0f5fabb1689992398c2ef36",
    "M3": "d54e557fc9e336e65dea64bf018808a29c4a7edf788a972be630a8557598e98a",
}
PINS = {
    "M1": {
        "Brace_History.csv": "2aed99bb9fdcfef16bc045237cc8a3145cd88d8a677f2efac8d8a25bdcb66c6b",
        "Column_Axial_History.csv": "e1cf8807629d64cc4e18350ba85579b8bb8e108b8cee4aaeae2b6486833b0748",
        "Member_States.csv": "218cff20f6f18643f53837cba23cc60caf3a20b7dbc69f14accdf2d27fc4f856",
        "Member_History_Index.json": "7e83874ac13b067b0da88940bc9709d3ba1d00d59a282ea6ddfb5ef9b0c1f433",
        "Full_Recorder_Index.json": "f6f18373e280290175431e97a267fdbb8c8f8accbb360b538a6ca3e1fa357245",
        "Concurrent_Final_Frame_Actions.csv": "c4f46fda62661c603012ca20f2eb67ae7de469263291f61883b108ad8c6e5cc8",
        "Buckling_Braces.json": "7cd64cee6610f05899cfcb5390d64b869f36028b86fc7ff5a586fa99a09ec958",
        "Energy_Balance.json": "1a2f3e23de2b63695f3fa59b0920106442da00c7e2edfc8b5c9454111df0ba09",
        "Designed_Reinforcement_In_Model.json": "860aa90d8bfc5ee320970408e80165f7e0bf21c891b90c338f422bc78ab6ecb0",
    },
    "M3": {
        "Brace_History.csv": "3a0038591f4ade02dce9711a395498a372b26902fec000f7f1b915c6cbbfb973",
        "Column_Axial_History.csv": "ab005f43b0dc66e5611ea4d517cdad9c122f0d488d5347930d420efe0b8957f8",
        "Member_States.csv": "74d16bddce47468cf080040bcc9c1d915975da1d22f807da7dad7fdbdcdb522c",
        "Member_History_Index.json": "87d43b6df2c7e40dd75977335bf71afc9242caa3109cee11bdb44f535615b320",
        "Full_Recorder_Index.json": "3a9a5b732f1ddfb64eb0767b48c9d1fc74838213f2081801edaa8b772f6683d0",
        "Concurrent_Final_Frame_Actions.csv": "1b8904977dd4628df2490f3bdb82395fa08d78086d31c9249a8141e94d682ffd",
        "Buckling_Braces.json": "cf5e7865ba6348f29dacf2e2ffcd323f1e3ecaa12dda02df12d0d2676f0cf3f4",
        "Energy_Balance.json": "1a150431a984a46b3896223e603d5730f84646eca6311282307505f896847782",
        "Designed_Reinforcement_In_Model.json": "c4af5876be314998197fad0ba79c0d471c47314c63e8d115507ff7b78d64db8c",
    },
}


def write(path, job, rows):
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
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


def axial_compare(data, run, design, clock, start):
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md] Compare signed native axial forces, without substituting squash for PMM.

    Following Review 62 and components.nbc105.member_strengths._squash. The
    curves for the confined PMM reference require member_strengths.bend,
    which launches OpenSees and is excluded from this offline review.
    """
    fields, full = r.audit.matrix(data / "Column_Axial_History.csv")
    names, labels, series = run["members"].group("COLUMN")
    built = r.read(data / "Designed_Reinforcement_In_Model.json")
    actual = {s["section_tag"]: s for s in built["layouts"] if s["kind"] == "COLUMN"}
    assigned = {
        row["member"]: row for row in design["frame_map"] if row["kind"] == "COLUMN"
    }
    sel = np.searchsorted(clock, run["members"].time.astype(float) - 1.0e-6)
    assert np.isfinite(full).all() and full.shape == (len(clock), 451)
    np.testing.assert_allclose(clock[sel], run["members"].time, rtol=0, atol=1e-6)
    axial, moment = [], []
    for j, name in enumerate(names):
        row = assigned[name]
        (idx,) = row["indices"]
        core = actual[built["frame_section"][str(idx)]]
        s = design["sections"][row["matched_id"]]
        steel = sum(p[2] for p in json.loads(s["fibres_y_z_mm_area_mm2"]))
        assert core["fco_MPa"] == 36 and core["fck_MPa"] == 45 and core["core_confined"]
        assert np.isclose(steel / 1300**2, core["steel_ratio"])
        assert (
            core["core_law"][0] == "Concrete04" and 0 < core["eps_cc"] < core["eps_cu"]
        )
        assert float(s["fy_MPa"]) == 550 and float(s["cover_mm"]) == 40
        assert float(s["link_mm"]) == core["hoop_mm"]
        assert np.isclose(core["fcc_MPa"], -core["core_law"][1] / 1000)
        ty = steel * 550 / 1000
        plain = 36 * (1300**2 - steel) / 1000
        confined = (
            core["fcc_MPa"] * ((1300 - 80 - core["hoop_mm"]) ** 2 - steel) / 1000 + ty
        )
        cap = 0.8 * (0.85 * plain + ty)
        n = full[:, j + 1]
        i, k = n.argmax(), n.argmin()
        level = fields[j + 1].split("_S")[1].split("_")[0]
        axial.append(
            dict(
                column=name,
                storey=level,
                cage=row["matched_id"],
                fcc_MPa=core["fcc_MPa"],
                compression_kN=n[i],
                compression_record_s=start + clock[i],
                min_N_kN=n[k],
                min_N_record_s=start + clock[k],
                max_T_over_FyAs=max(0.0, -n[k]) / ty,
                compression_over_040=max(0.0, n[i]) / 30420,
                compression_over_080P0=max(0.0, n[i]) / cap,
                compression_over_confined_squash=max(0.0, n[i]) / confined,
                inside_axial_grid=int(-0.97 * ty <= n[k] <= n[i] <= 55000.0),
            )
        )
        for end in "IJ":
            my, mz = [
                series[:, j, labels.index(key + end)].astype(float)
                for key in ("MY_", "MZ_")
            ]
            req = abs(my) + abs(mz)
            a = req.argmax()
            moment.append(
                dict(
                    column=name,
                    end=end,
                    storey=level,
                    simultaneous_N_kN=-float(series[a, j, labels.index("N")]),
                    My_kNm=my[a],
                    Mz_kNm=mz[a],
                    max_abs_sum_kNm=req[a],
                    sum_record_s=start + clock[sel[a]],
                    confined_PMM="NO_MATCHED_CURVES",
                )
            )
    assert len(axial) == 450 and len(moment) == 900
    return axial, moment


def braces(data, run, aligned, clock, start, expected):
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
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
        13: expected,
    }
    return result, legs


def receivers(model, legs, clock, start):
    # Actual endpoints matter because REPLACE moves the two FVD legs off the host-brace nodes.
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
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
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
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
    """[REF docs/source/docs/validation/20261231_REVIEW63/members63.py.md]"""
    gate()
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
    linear = r.read(target / "Linear_Results.json", LINEAR[layout])
    assert design["model_sha256"] == identity["job"]["model_sha256"]
    assert {r["column"] for r in linear["columns_present_bars"]} == set(states)
    assert {r["beam"] for r in linear["beams"]} == {
        r["member"] for r in run["states"] if r["category"] == "BEAM"
    }
    aligned = bar_pack.design_rows(design, linear)
    assert not card["devices"] and n_devices == 0
    assert not (data / "Device_Accepted_Step_History.csv").exists()
    assert not (data / "Device_Demand_Summary.csv").exists()
    assert r.read(data / "Energy_Balance.json")["final"]["device_kJ"] == 0
    axial, bend = axial_compare(data, run, design, clock, start)
    braces_out, steel = braces(data, run, aligned, clock, start, n_braces)
    apex = receivers(model, steel, clock, start)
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
    assert len(apex) == n_braces // 2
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
        work_sign="ABSENT",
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
    assert not any(key.startswith("openseespy") for key in sys.modules)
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
        (
            "Axial",
            axial,
            [
                "compression_over_040",
                "compression_over_080P0",
                "compression_over_confined_squash",
                "max_T_over_FyAs",
            ],
        ),
        ("MomentDemand", bend, ["max_abs_sum_kNm"]),
    ]:
        if not rows:
            continue
        for k in keys:
            obj = max(rows, key=lambda x: x[k])
            print(name, k, next(iter(obj.values())), obj[k])
        write(destination / f"{layout}{name}63.csv", job, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    dest.mkdir(parents=True, exist_ok=True)
    r.prepare(out)
    for layout in CASES:
        audit(layout, dest / layout)
