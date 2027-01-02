"""Compare saved Trial 3 histories on their native clocks. No solver or remote restore.

[REF docs/validation/20261231_MEMBER_DETAILS/README.md]
"""
from __future__ import annotations

import csv
import hashlib
import json

import numpy as np

from components.nbc105 import member_details as details
from components.nonlinear_time_history import member_loops
from components.ui import run_queue
from components.ui.member_details_tab import label


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def clock(values, t, what):
    """The same saved step is required. Never interpolate a missing observation."""
    require(len(t) > 1 and np.isfinite(t).all() and np.all(np.diff(t) > 0), f"Bad clock in {what}")
    require(np.shape(values) == t.shape and np.allclose(values, t, atol=1e-6, rtol=0), f"Time mismatch in {what}")


def numeric(path, t=None):
    with path.open(encoding="utf-8-sig") as stream:
        names = next(csv.reader(stream))
        data = np.loadtxt(stream, delimiter=",", ndmin=2)
    require(len(set(names)) == len(names) == data.shape[1] and np.isfinite(data).all(), path.name)
    table = dict(zip(names, data.T))
    if t is not None:
        clock(table["time_s"], t, path.name)
    return table


def check_gate(run, folder, place):
    identity = read(folder.parent / "Identity.json")
    done = read(folder.parent / "Finished.json")
    cfg, job, gate = identity["config"], identity["job"], done["gate"]
    result = read(folder / "Completed.json")
    require(job["id"] == run["name"] and done["run"] == folder.name and job["layout"] == run["layout"]
            and result["event"] == run["event"] and result["orientation"] == run["orientation"]
            and result["status"] == "NONLINEAR_RC_PROCESS_FINISHED", "Completion identity mismatch")
    require(job["model_sha256"] == result["model_sha256"] == cfg["expected_model_sha256"]
            and cfg["expected_boundary_sha256"] == digest(folder / "Wall_Boundary_Zones.json")
            and done["identity_sha256"] == digest(folder.parent / "Identity.json")
            and done["completed_sha256"] == digest(folder / "Completed.json")
            and done["member_sha256"] == digest(place / "Member_History.f32"), "Model or history digest mismatch")
    require(cfg["convergence_tolerance"] == 1e-7 and cfg["final_relaxed_tolerance"] is None
            and gate["accepted_channels_finite"] and gate["time_monotonic"]
            and abs(gate["achieved_time_s"] - run["length_s"]) < 1e-6
            and done["cuts"]["peak_matches"] == 375
            and done["cuts"]["states"] == gate["accepted_states"], "Missing completion or wall cut coverage")
    return gate


def accepted(place, run, h):
    folder = place.parents[1]
    gate = check_gate(run, folder, place)
    shear = numeric(place / f"BaseShear_RoofDisplacement_{run['orientation']}.csv")
    t = shear["time_s"]
    require(len(t) == gate["accepted_states"] and t[0] == 0 and np.all(np.diff(t) > 0)
            and abs(t[-1] - gate["achieved_time_s"]) < 1e-6, "Incomplete accepted steps")
    step = numeric(place / "Step_Performance.csv")
    # The performance log writes six significant digits. Check dt against the full clock below.
    require(len(step["time_s"]) == len(t)-1 and np.all(np.diff(step["time_s"]) > 0)
            and np.allclose(step["time_s"], t[1:], rtol=0, atol=5.01e-6), "Performance clock mismatch")
    require(np.allclose(step["dt_s"], np.diff(t), rtol=1e-6, atol=1e-9), "Wrong adaptive steps")
    require((place / "Member_History.f32").stat().st_size == h.data.nbytes
            and all(np.isfinite(h.data[j:j+8]).all() for j in range(0, len(h.time), 8)), "Nonfinite or partial history")
    nearest = np.searchsorted(t, h.time.astype(float) - 1e-6)
    require(np.all(nearest < len(t)) and nearest[0] == 0 and nearest[-1] == len(t)-1, "Unmatched sample range")
    clock(t[nearest], h.time, "Member history")
    return shear, nearest


def crosscheck(place, h, t, ix):
    """Independent sign and channel checks for every sampled column and coupling hinge."""
    axial = numeric(place / "Column_Axial_History.csv", t)
    names, channels, data = h.group("COLUMN")
    mapping = {k.split("_")[0][1:]: k for k in axial if k.startswith("C") and k.endswith("_N_kN")}
    require(len(mapping) == len(names) == len(axial)-1, "Column coverage mismatch")
    for k, n in enumerate(names):
        require(np.allclose(-axial[mapping[n]][ix], data[:, k, channels.index("N")], rtol=2e-6, atol=1e-4), "Column axial sign or sample")
    hinges = numeric(place / "Coupling_Beam_History.csv", t)
    names, channels, data = h.group("COUPLING BEAM")
    require(len(hinges) == 1+2*len(names), "Hinge count mismatch")
    for k, n in enumerate(names):
        for field in ("V_kN", "slip_m"):
            require(np.allclose(hinges[f"L{n}_{field}"][ix], data[:, k, channels.index(field)],
                                rtol=2e-6, atol=1e-5 if field == "V_kN" else 1e-10), f"Hinge {n} {field} sign or sample")
    return hinges


def devices(path, members, t):
    """Check each FVD independently, even when rows of the CSV are interleaved."""
    histories = {m["member"]: [] for m in members}
    if not histories:
        require(not path.exists() or path.stat().st_size == 0, "Unexpected device evidence")
        return {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            require(row["device_kind"] == "FVD", "Wrong device kind")
            histories[row["source_frame"]].append(tuple(float(row[k]) for k in
                ("time_s", "relative_displacement_m", "signed_force_kN", "relative_velocity_m_s")))
    for name, pairs in histories.items():
        values = np.asarray(pairs)
        require(values.shape == (len(t), 4) and np.isfinite(values).all(), "Incomplete FVD history")
        clock(values[:, 0], t, "Damper " + name)
        histories[name] = values[:, 1:].T
    return histories


def maxwell(t, x, force, velocity):
    """Recover terminal travel relative to t0 from the series spring and nonlinear dashpot."""
    k, cd, alpha = 362478.46104403114, 5200., .4
    v = np.sign(force) * (abs(force)/cd)**(1/alpha)
    piston = np.r_[0., np.cumsum(.5*(v[1:]+v[:-1])*np.diff(t))]
    delta = x-x[0] - ((force-force[0])/k + piston)
    return dict(error_mm=1e3*abs(delta).max(), work_kJ=.5*np.dot(force[1:]+force[:-1], np.diff(x)),
                terminal_speed=abs(velocity).max(), inferred_speed=abs(v).max(), piston_mm=1e3*abs(piston).max())


def retries(diagnostics):
    """Repeated and split steps of a run. The solver writes the count of splits only from the first split on, so a missing one means zero."""
    return dict(retries=diagnostics["attempts"] - diagnostics["accepted_steps"], bisections=diagnostics.get("bisections", 0))


def trace(run, place, h, audit):
    """Identify extremes, preserving the paired ordinate and its actual time in each row."""
    name, layout = label(run), run["layout"]
    shear, ix = accepted(place, run, h)
    t = shear["time_s"]
    hinges = crosscheck(place, h, t, ix)
    folder = place.parents[1]
    panels = read(folder / "Wall_Boundary_Zones.json")["panels"]
    summary = read(folder / "Completed.json")["summary"]["cases"][0]
    ds = summary["diagnostics"]
    require(ds["accepted_test_tolerance"] == 1e-7 and ds["accepted_steps"] == len(t)-1
            and ds.get("relaxed_steps", 0) == 0, "Convergence evidence")
    base = dict(run=name, schedule=audit["schedule"])
    audit.update(samples=len(ix), accepted=len(t), **retries(ds), duration=t[-1], full=read(folder.parent / "Finished.json")["gate"]["full_record_duration_s"])
    for axis in "XY":
        roof, force = shear[f"roof_U{axis}_m"]*1000, shear[f"base_shear_{axis}_kN"]
        i, j = np.argmax(abs(roof)), np.argmax(abs(force))
        audit.update({axis+k: float(v) for k, v in zip(("_roof", "_t", "_force_at_roof", "_shear", "_at", "_roof_at_shear"),
                      (roof[i], t[i], force[i], force[j], t[j], roof[j]))})
    cuts = inspect_walls(place, base, layout, h)
    members = {kind: details.members(layout, kind) for kind in details.FAMILIES}
    frames = read(folder / "Reinforcement_Design.json")["frame_map"]
    zones = {(r["kind"], r["member"], r["zone"] or "START"): r for r in frames}
    for family, expected in (("Beam", 750), ("Column", 450), ("Shear wall", 225), ("Coupling beam", 100)):
        require(len(set(m["member"] for m in members[family])) == len(members[family]) == expected, "Member list")
    for group in ("BEAM", "COLUMN"):
        # Check the actual run's piece-to-zone assignment before using the UI mapping.
        record, = [g for g in h.index["groups"] if g["category"] == group]
        mapping = {i: row["member"] for row in frames if row["kind"] == group for i in row["indices"]}
        require(len(mapping) == len(record["members"]) and
                all(mapping[tag - 100001] == obj for tag, obj in zip(record["tags"], record["members"])), "Frame order")
    fvd = devices(place / "Device_Accepted_Step_History.csv", members["Damper"], t)
    brace = numeric(place / "Brace_History.csv", t) if members["Steel brace"] else {}
    require(len(brace) == (1+2*len(members["Steel brace"]) if brace else 0), "Brace coverage")
    result, selected = [], {}
    for kind, objects in members.items():
        best = None
        record = dict(base, kind=kind, members=len(objects), traces=0, sign_x=0, sign_y=0, z_count=0)
        if not objects:
            result.append(dict(record, source="Absent"))
            continue
        for obj in objects:
            mid = obj["member"]
            for zone in details.ZONES if kind == "Beam" else ("START",):
                if kind == "Beam" and not obj[zone.lower()]:
                    continue
                if kind in ("Beam", "Column"):
                    entry = zones[kind.upper(), mid, zone]
                    if kind == "Beam":
                        require(sorted(entry["indices"]) == sorted(member_loops._zones()[mid][zone]), "Zone reassigned")
                    response = member_loops._from_histories(h, obj, zone, run=name)
                    require(response["tag"]-100001 in entry["indices"], "Selected end outside zone")
                elif kind == "Shear wall":
                    response = member_loops._from_histories(h, obj, panels=panels, run=name)
                else:
                    if kind == "Coupling beam":
                        oid = obj["source"].split()[-1]
                        require(oid == details.curves()["hinges"][mid]["object"], "Coupling object mismatch")
                        x, y = hinges[f"L{oid}_slip_m"], hinges[f"L{oid}_V_kN"]
                        source, at, xlabel, ylabel = "Coupling_Beam_History.csv", "shear hinge", "Slip at midspan (mm)", "Shear (kN)"
                    elif kind == "Steel brace":
                        x, y = brace[f"B{mid}_extension_m"], brace[f"B{mid}_N_kN"]
                        source, at, xlabel, ylabel = "Brace_History.csv", "whole brace", "Extension (mm)", "Axial force (kN), tension positive"
                    else:
                        x, y, velocity = fvd[mid]
                        for key, value in maxwell(t, x, y, velocity).items():
                            if key not in record or (value < record[key] if key == "work_kJ" else value > record[key]):
                                record[key], record[key+"_id"] = value, mid
                        source, at, xlabel, ylabel = "Device_Accepted_Step_History.csv", "damper terminals", "Terminal movement (mm)", "Force (kN)"
                    response = member_loops._trace(t, x, y, run=name, source=source, where=at, xlabel=xlabel, ylabel=ylabel, scale=1e3)
                x = response["x"] * response["scale"]
                y = response["y"]
                record["traces"] += 1
                record["sign_x"] += int(x.min() < 0 < x.max())
                record["sign_y"] += int(y.min() < 0 < y.max())
                record["z_count"] += int(response.get("axis") == "Z")
                if best is None:
                    record.update(source=response["source"], points=response["samples"], abscissa="Local Y or Z curvature (1/km)" if kind == "Column" else response["xlabel"].split(",")[0],
                                  ordinate=response["ylabel"].split(", tension")[0])
                for key, series, paired in (("x", x, y), ("y", y, x)):
                    for sign, index in (("min", series.argmin()), ("max", series.argmax())):
                        code = key+"_"+sign
                        if code not in record or (series[index] < record[code] if sign == "min" else series[index] > record[code]):
                            record.update({code: series[index], code+"_pair": paired[index], code+"_time": response["time_s"][index],
                                           code+"_id": f"{mid} S{obj['storey']} {response['where']}"})
                if best is None or np.ptp(x) > best[0]:
                    best = np.ptp(x), obj, zone, response
        require(record["traces"] == (1778 if kind == "Beam" else len(objects)), "Incomplete coverage")
        selected[kind] = best[1:]
        result.append(record)
    return result, selected, cuts


def inspect_walls(place, base, layout, h):
    """RC reference and component equilibrium at the total peak are independent."""
    with (place / "Wall_Pier_Checks.csv").open(encoding="utf-8-sig") as stream:
        records = list(csv.DictReader(stream))
    expected = {m["member"]: m for m in details.members(layout, "Shear wall")}
    names, channels, data = h.group("PIER")
    require(len(names) == len(set(names)) == 375 and {n.split("@")[0] for n in names} == set(expected), "Pier cuts")
    require(len(records) == len(expected) == 225 and {r["pier"] for r in records} == set(expected), "Wall pier list")
    for r in records:
        require(float(r["plate_mm"]) == expected[r["pier"]]["plate_mm"], "Installed plate mismatch")
        residual = float(r["signed_total_kN"]) - sum(float(r[k]) for k in ("signed_plate_kN", "signed_rc_kN", "signed_link_kN"))
        require(abs(residual) < .01, "Pier components do not sum to signed peak")
    result = []
    for axis in "XY":
        group = [r for r in records if r["pier"].startswith(axis)]
        uses = [float(r["rc_peak_stress_MPa"]) / float(r["rc_reference_MPa"]) for r in group]
        a = group[int(np.argmax(uses))]
        b = max(group, key=lambda r: abs(float(r["signed_total_kN"])))
        choices = [j for j, n in enumerate(names) if n.startswith(axis)]
        forces = data[:, choices, channels.index("V_PLATE_kN")]
        i, j = np.unravel_index(np.argmax(abs(forces)), forces.shape)
        result.append(dict(base, axis=axis, piers=len(group), cuts=len(choices), rc_id=a["pier"], rc_ratio=max(uses),
                           above=sum(v > 1 for v in uses), total_id=b["pier"], time=float(b["peak_s"]),
                           **{k: float(b[f"signed_{k}_kN"]) for k in ("total", "rc", "link", "plate")},
                           sampled_id=names[choices[j]], sampled=float(forces[i, j]), sampled_s=float(h.time[i])))
    return result


def references(c):
    """Check the archived component tests separately from the earthquake observations."""
    report = []

    def pair(label, family, a, b, units):
        x, y = np.asarray(a), np.asarray(b)
        require(x.ndim == 1 and x.shape == y.shape and x.size >= 3 and np.isfinite([x, y]).all(), label)
        report.append(dict(name=label, test=family, points=x.size, units=units,
                           x_min=x.min(), x_max=x.max(), y_min=y.min(), y_max=y.max()))

    laws = c["laws"]
    require(laws["cover"]["law"] == ["Concrete01", -36000, -.002, 0, -.006]
            and c["concrete"]["cube_MPa"] == 45 and c["concrete"]["cylinder_MPa"] == 36
            and laws["wall web"]["law"][:3] == ["ConcreteCM", -36000, -.002], "Grade or cover law")
    require(laws["bar"]["law"][1] == 550000 and laws["plate"]["law"] == ["J2Plasticity", 345, 0]
            and laws["brace"]["law"][1] == 345000, "Steel strength")
    for name, law in laws.items():
        units = "m / kN" if law["law"][0] == "Pinching4" else "strain / MPa"
        pair(name, law["law"][0], law["strain"], law["stress"], units)
        pair(name, "Calculated cycle", law["cycle_strain"], law["cycle_stress"], units)
    require(set(c["loops"]) == set(c["sections"]), "Section comparison coverage")
    for name, law in {**c["sections"], **c["walls"]}.items():
        points = laws[law["law"]]
        cmd = points["law"]
        require(law["ecu"] > law["ecc"] > 0 and law["fcc"] > 36 and
                np.isclose(-cmd[1]/1000, law["fcc"]) and np.isclose(-cmd[2], law["ecc"])
                and abs(max(points["stress"]) - law["fcc"]) < .001, "Core peak or limit " + name)
        if name in c["sections"]:
            require(cmd[0] == "Concrete04" and np.isclose(-cmd[3], law["ecu"]) and cmd[4] == 36000000,
                    "Concrete04 input " + name)
        else:
            require(cmd[0] == "ConcreteCM", "Wall end material")
    for name, curve in c["loops"].items():
        pair(name, "Frame cycle Y", curve["curvature"], curve["moment"], "1/m / kN·m")
        require(curve["ended"] == "all cycles", "Incomplete section " + name)
    for name, hinge in c["hinges"].items():
        law = laws[hinge["law"]]
        pts = hinge["points"]
        require(law["law"][0] == "Pinching4" and np.all(np.diff(np.asarray(pts)[:, 0]) > 0)
                and np.allclose(pts, [(law["law"][i+1], law["law"][i]) for i in (1, 5, 7)])
                and abs(max(law["stress"]) - pts[1][1]) < .1, "Hinge backbone " + name)
    b = c["brace"]
    require(np.isclose(np.pi * (b["width_m"] - b["wall_m"]) * b["wall_m"] * 345000, b["yield_kN"]), "Tube area")
    require(b["loop"]["ended"] == "all cycles", "Brace cycle incomplete")
    pair("CHS", "Brace cycle", b["loop"]["extension_m"], b["loop"]["force_kN"], "m / kN")
    damper = c["damper"]
    require(damper["Cd"] == 5200 and damper["alpha"] == .4 and np.isclose(damper["K"], 362478.461), "Maxwell input")
    for v in damper["loops"]:
        pair(f"FVD ±{v['stroke_m']*1000:g} mm", "Maxwell cycle", v["movement_m"], v["force_kN"], "m / kN")
        require(np.allclose([min(v["movement_m"]), max(v["movement_m"])], [-v["stroke_m"], v["stroke_m"]]),
                "Damper amplitude")
    return report


def cover_summary(run, place, h, audit):
    """Check the governing beam and column cover, with core compression at the same end and time."""
    model = read(place / "Designed_Reinforcement_In_Model.json")
    with (place / "Material_States.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    result = []
    for kind in ("Beam", "Column"):
        family = kind.upper()
        v = member_loops.cover_peak(h, model, family)
        saved = [r for r in rows if r["category"] == family]
        require(len(saved) == len({r["element"] for r in saved}) == v["segments"], "Missing frame state")
        actual, = [r for r in saved if int(r["element"]) == v["element"]]
        require(actual["member"] == v["member"] and v["limit"] == .006
                and v["flagged"] == sum(bool(r["COVER_LOST_s"]) for r in saved)
                and min(float(r["cover_compression_strain"]) for r in saved) == float(actual["cover_compression_strain"])
                and float(f"{-v['strain']:.6g}") == float(actual["cover_compression_strain"]), "Cover strain mismatch")
        if v["samples"]:
            require(float(f"{v['first']:.6g}") == float(actual["COVER_LOST_s"]), "Cover crossing mismatch")
        member, = [m for m in details.members(run["layout"], kind) if m["member"] == v["member"]]
        result.append(dict(run=label(run), schedule=audit["schedule"], kind=kind, storey=member["storey"], **v))
    return result
