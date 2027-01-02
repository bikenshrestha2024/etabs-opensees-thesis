"""Reconcile supplementary comparisons using published, closed Trial 3 intervals.

[REF docs/validation/20261231_FINAL_RUNS/README.md]
[REF docs/validation/20261231_REVIEW58/cuts58.py]"""
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from components.nonlinear_time_history.buckling_braces import deformation_limits
from components.nonlinear_time_history import aci_wall_shear as aci, record_demands, wall_steel_plates as steel


def _require(test, label):
    if not test:
        raise ValueError(f"Inconsistent Trial 3 wall evidence: {label}")


def _near(x, y, label):
    _require(math.isclose(float(x), float(y), rel_tol=2e-6, abs_tol=1e-7), label)


def _read(p):
    return json.loads(p.read_bytes())


def _plate_fields(actions, length, plate):
    """Thickness mathematically needed at the recorded actions, holding force distribution fixed."""
    v, n, m = (actions[:, :, i] for i in (6, 7, 8))
    scale = 1000 / (steel.EXPECTED_YIELD * steel.FY * length)
    bending = 4000 * np.abs(m) * scale / length
    shear = abs(v) * scale
    axial = n * scale
    effective = (bending + np.sqrt(bending**2 + 4 * axial**2)) / 2
    need = np.maximum(np.sqrt(effective**2 + 3 * shear**2), shear / steel.SHEAR_YIELD)
    _, use = steel.elastic_use(dict(length_mm=length, plate_mm=plate), n, m, abs(v), expected=True)
    _require(np.all((use > 1) == (need > plate)), "thickness and interaction disagree")
    return use, need


def _signed(folder, end, cuts, piers, targets):
    """Replay one verified stream in bounded chunks. Preserve signs until taking an envelope."""
    names = cuts["cuts"]
    labels = cuts["channels"]
    _require(len(names) == len({tuple(c) for c in names}) == end["cuts"]["peak_matches"] == 375, "cuts")
    _require({i for i, z in names} == set(piers) and len(piers) == 225, "pier IDs")
    _require(len(labels) == 24 and [labels[i] for i in (0, 6, 7, 8, 12, 18)] ==
             ["V_kN", "V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm", "RC_V_kN", "LINK_V_kN"], "channels")
    selected = {w: [i for i, (name, _) in enumerate(names) if name == w] for w in set(targets.values())}
    _require(all(selected.values()), "requested pier")
    digest, last, states = hashlib.sha256(), -1, 0
    heights = np.array([z for _, z in names])
    length = np.array([piers[w]["length_mm"] for w, _ in names])
    plate = np.array([piers[w]["plate_mm"] for w, _ in names])
    _require(np.all(length > 0) and np.all(plate > 0), "plate dimensions")
    rc, envelopes, peak_times = np.full(len(names), -1.), np.full((2, len(names)), -1.), np.zeros((2, len(names)))
    rc_time, peaks = np.zeros(len(names)), {w: {} for w in selected}
    width = 1 + len(names) * len(labels)
    with (folder / "SignedCuts/Actions.f64").open("rb") as raw:
        while block := raw.read(width * 8 * 128):
            digest.update(block)
            rows = np.frombuffer(block, dtype="<f8").reshape(-1, width)
            t, x = rows[:, 0], rows[:, 1:].reshape(-1, len(names), len(labels))
            _require(np.isfinite(rows).all() and t[0] > last and np.all(np.diff(t) > 0)
                     and (states or t[0] == 0), "accepted times")
            last, states = t[-1], states + len(t)
            _require(np.max(abs(x[:, :, 0] - x[:, :, 6] - x[:, :, 12] - x[:, :, 18])) < 1e-5, "signed force balance")
            part = abs(x[:, :, 12])
            idx = part.argmax(axis=0)
            high = part[idx, np.arange(len(names))]
            rc_time = np.where(high > rc, t[idx], rc_time)
            rc = np.maximum(rc, high)
            use, need = _plate_fields(x, length, plate)
            for k, values in enumerate((use, need)):
                idx = values.argmax(axis=0)
                high = values[idx, np.arange(len(names))]
                peak_times[k] = np.where(high > envelopes[k], t[idx], peak_times[k])
                envelopes[k] = np.maximum(envelopes[k], high)
            for w, ids in selected.items():
                a = x[:, ids, :]
                values = {"shear": abs(a[:, :, 0])}
                if w == targets.get("plate_use"):
                    values["interaction"] = use[:, ids]
                for kind, v in values.items():
                    i, j = np.unravel_index(v.argmax(), v.shape)
                    if v[i, j] > peaks[w].get(kind, {}).get("peak", -1):
                        peaks[w][kind] = dict(peak=float(v[i, j]), time=float(t[i]), z=float(heights[ids[j]]), forces=a[i, j].copy())
    _require(digest.hexdigest() == cuts["data_sha256"] == end["cuts"]["data_sha256"], "signed file hash")
    _require(states == cuts["states"] == end["cuts"]["states"], "state count")
    _near(last, cuts["identity"]["duration_s"], "end time")
    rc_peak, plate_peaks = {}, {}
    for k, (w, z) in enumerate(names):
        if w not in rc_peak or rc[k] > rc_peak[w][0]:
            rc_peak[w] = float(rc[k]), float(rc_time[k]), z
        pp = plate_peaks.setdefault(w, {})
        for j, (val, when) in enumerate((("plate_ratio", "plate_time_s"), ("required_mm", "required_time_s"))):
            if envelopes[j, k] > pp.get(val, -1):
                pp[val], pp[val + "_z_m"], pp[when] = float(envelopes[j, k]), z, float(peak_times[j, k])
    ratios = {}
    for w, (force, time, z) in rc_peak.items():
        row = piers[w]
        _near(force, row["rc_peak_abs_kN"], "RC-only force")
        stress = force * 1000 / (.8 * row["length_mm"] * row["net_rc_mm"])
        _near(stress, row["rc_peak_stress_MPa"], "RC-only stress")
        _near(row["rc_reference_MPa"], .62 * math.sqrt(45), "M45 net RC reference")
        ratios[w] = stress / row["rc_reference_MPa"]
    return peaks, ratios, rc_peak, plate_peaks


def _wall_evidence(folder, refs, piers_out=None):
    """Match each flagged geometry and criterion to its own saved interval, with local times in seconds."""
    folder = Path(folder)
    wanted = {"wall_shear", "wall_shear_pier_concrete", "wall_shear_storey_concrete", "plate_use"}
    flags = [r for r in refs if r["key"] in wanted and r["use"] > 1]
    if not flags and piers_out is None:
        return {}
    _require(len({r["key"] for r in flags}) == len(flags), "duplicate reference")
    end = _read(folder.parent / "Finished.json")
    cuts = _read(folder / "SignedCuts/Receipt.json")
    completed = _read(folder / "Completed.json")
    axis = completed["orientation"]
    _require(axis in ("XY", "YX") and end["run"] == folder.name, "run name")
    _require(all(r.get("run", folder.parent.name) == folder.parent.name == cuts["identity"]["job"] for r in flags), "run ID")
    _require(hashlib.sha256((folder / "Completed.json").read_bytes()).hexdigest() == end["completed_sha256"], "completion hash")
    data = folder / "NONLINEAR_RC" / axis
    wall = _read(data / "Wall_Coupling_Checks.json")
    _require(wall["model_sha256"] == completed["model_sha256"] == cuts["identity"]["model_sha256"] ==
             _read(folder / "Inputs.json")["model_sha256"], "model hash")
    piers = {r["pier"]: r for r in wall["piers"]}
    rows = {(r["member"], str(r["storey"])): r for r in wall["aci_wall_shear"]}
    _require(len(rows) == len(wall["aci_wall_shear"]) and len(piers) == len(wall["piers"]), "duplicate member")
    targets = {r["key"]: r["Element"] for r in flags if r["key"] != "wall_shear_storey_concrete"}
    peaks, ratios, rc_peak, plate_peaks = _signed(folder, end, cuts, piers, targets)
    out = {}
    for r in flags:
        key, name, level = r["key"], r["Element"], str(r["Storey"])
        if key == "plate_use":
            peak = peaks[name]["interaction"]
            _require(peak["peak"] >= r["use"] - 1e-6, "sampled interaction above all-step peak")
            run = dict(index=_read(data / "Full_Recorder_Index.json"), folder=folder, data=data)
            strains = record_demands.plate_strains(run, record_demands.wall_shells(run))
            (_, _, _, strain, limit), = [x for x in strains if x[2] == name and str(x[1]) == level]
            v, n, m = peak["forces"][6:9]
            out[key] = dict(time_s=peak["time"], check="Same-pier vertical strain envelope", ratio=strain/limit,
                interaction=peak["peak"], evidence=f"All-step N-M-V {peak['peak']:.5f} at z {peak['z']:g} m. N {n:.1f} kN, M {m:.1f} kNm, V {v:.1f} kN. Independent strain {strain:.7f} / {limit:g}, time unavailable.",
                action="Verify plate stress recovery, restraint, buckling and transfer. Peak strain is not simultaneous proof.",
                source="SignedCuts/Actions.f64, V/N/M_PLATE and Wall_Plate_Peak_Strain.out, eps_22")
            continue
        a = rows[name, level]
        storey = key == "wall_shear_storey_concrete"
        _require(a["decides"] == "plate" and a["scope"] == ("STOREY" if storey else "PIER"), "plate screen")
        _near(a["use"], a["stress_MPa"]/a["limit_MPa"], "plate ratio")
        if storey:
            axis_name = name.split()[1]
            field = f"S{level}_walls_V{axis_name}_kN"
            with (data / aci.STOREY_FORCES).open(encoding="utf-8-sig") as stream:
                names = next(csv.reader(stream))
                t, forces = np.loadtxt(stream, delimiter=",", usecols=(names.index("time_s"), names.index(field)), unpack=True)
            _require(len(t) == cuts["states"] and np.isfinite(forces).all() and np.all(np.diff(t) > 0), field)
            i = int(abs(forces).argmax())
            group = [x for x in piers.values() if x["pier"].startswith(axis_name) and (x["pier"], level) in rows]
            area = sum(x["length_mm"] * x["thickness_mm"] for x in group)
            _near(abs(forces[i])*1000/area, a["stress_MPa"], field)
            worst = max(group, key=lambda x: ratios[x["pier"]])["pier"]
            time = float(t[i])
            evidence = f"Concurrent {axis_name} walls {forces[i]:.1f} kN. Largest individual RC ratio at {worst}."
            action = "Verify storey shear transfer and individual RC piers. Never sum independent peaks."
            source = f"Storey_Forces_History.csv, {field}"
        else:
            peak = peaks[name]["shear"]
            time = peak["time"]
            v, steel_v, concrete, link = peak["forces"][[0, 6, 12, 18]]
            _near(abs(v), piers[name]["shear_kN"], "pier peak")
            _near(abs(v)*1000/(piers[name]["length_mm"]*piers[name]["thickness_mm"]), a["stress_MPa"], "pier stress")
            group = [piers[name]]
            worst = name
            evidence = f"z {peak['z']:g} m. Total {v:.1f}, plate {steel_v:.1f}, RC {concrete:.1f}, link {link:.1f} kN."
            action = "Verify net RC stress and transfer across plate and jambs. Plate capacity alone cannot establish transfer."
            source = "SignedCuts/Actions.f64, signed V components"
        basic = .8*.62*math.sqrt(45) if key == "wall_shear" else aci.limit(45., 550., min(x["horizontal_ratio"] for x in group), single=not storey).allowed
        _near(a["stress_MPa"]/basic, r["use"], "wall reference ratio")
        out[key] = dict(time_s=time, check="Total shear on plate alone", ratio=a["use"],
            rc_ratio=ratios[worst], rc_time_s=rc_peak[worst][1], rc_pier=worst,
            evidence=evidence + f" Peak net RC reference {ratios[worst]:.5f} at {rc_peak[worst][1]:.5f} s.",
            action=action, source=source + " and Wall_Coupling_Checks.json, aci_wall_shear and piers")
    worst = max(ratios, key=ratios.get)
    for result in out.values():
        result.update(rc_piers_over=sum(u > 1 for u in ratios.values()), rc_worst=worst, rc_max=ratios[worst], rc_when=rc_peak[worst][1])
    if piers_out is not None:
        floors = {r["member"]: int(r["storey"]) for r in rows.values() if r["scope"] == "PIER"}
        _require(len(floors) == 225 and set(piers) == set(floors), "incomplete pier levels")
        for w, row in piers.items():
            force, time, z = rc_peak[w]
            limit_kN = row["rc_reference_MPa"] * .8 * row["length_mm"] * row["net_rc_mm"] / 1000
            piers_out.append(dict(pier=w, storey=floors[w], rc_ratio=ratios[w], rc_time_s=time,
                                  rc_shear_kN=force, rc_limit_kN=limit_kN, rc_z_m=z,
                                  plate_mm=row["plate_mm"], **plate_peaks[w]))
    return out


def _trace(data, name, columns, gate):
    path = data / name
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream))
        targets = ["time_s", *columns]
        if any(header.count(key) != 1 for key in targets):
            raise ValueError(f"{name} has a missing or repeated channel.")
        values = np.loadtxt(stream, delimiter=",", usecols=[header.index(k) for k in targets], ndmin=2)
    time = values[:, 0]
    if (len(time) != gate["accepted_states"] or not np.isfinite(values).all() or time[0] != 0
            or not np.all(np.diff(time) > 0) or not math.isclose(time[-1], gate["achieved_time_s"], abs_tol=1e-7)):
        raise ValueError(f"{name} is incomplete or its time grid is invalid.")
    return dict(zip(targets, values.T))


def _compare(ref, force, limit, ratio, check, time_s, evidence, action, source):
    if not (math.isfinite(ratio) and ratio >= 0 and limit > 0 and force >= 0
            and math.isclose(force / limit, float(ref["use"]), rel_tol=1e-6)):
        raise ValueError(f"{ref['run']} {ref['key']} does not match its force history or limit.")
    return dict(time_s=round(float(time_s), 9), ratio=float(ratio), check=check,
                evidence=evidence, action=action, source=source,
                demand_kN=float(force), reference_kN=float(limit))


def _beam_envelopes(data, design, strength, index, checks, run, gate):
    """Review 58 simultaneous sampled force sensitivity, not a code criterion or a transfer design."""
    idx = json.loads((data / "Member_History_Index.json").read_bytes())
    group, = (g for g in idx["groups"] if g["category"] == "COUPLING BEAM")
    names = group["members"]
    lintels = {b["object"]: b for b in strength["lintels"]}
    cages = {b["beam"]: b for b in design["coupling_beams"]}
    geom = strength["geometry"]
    if (len(names) != 100 or len(set(names)) != len(names) or len(cages) != len(names)
            or [c["beam"] for c in checks] != names or set(names) != set(lintels)
            or dict(zip(names, group["tags"], strict=True)) != index["coupling_hinges"]
            or strength["model_data_sha256"] != design["model_sha256"]
            or geom != dict(depth_m=1.5, fck_mpa=45., ln_m=2., tw_m=.6)
            or group["length_m"] != [geom["ln_m"]] * len(names)
            or group["channels"] != ["V_kN", "N_kN", "V_OUT_kN", "T_kNm", "M_kNm", "M_OUT_kNm", "slip_m"]
            or idx["data"] != "Member_History.f32" or idx["first_column"] != "time_s"):
        raise ValueError("Inconsistent sampled coupling beam identities, geometry or channels.")
    raw = np.memmap(data / "Member_History.f32", mode="r", dtype="<f4").reshape(-1, idx["columns"])
    t = np.array(raw[:, 0], dtype=float)
    start = 1 + group["first"]
    snap = np.array(raw[:, start:start + 7 * len(names)], dtype=float).reshape(len(t), len(names), 7)
    if (not np.isfinite(snap).all() or not np.isfinite(t).all() or t[0] != 0
            or not np.all(np.diff(t) > 0) or not math.isclose(t[-1], gate["achieved_time_s"], abs_tol=1e-5)):
        raise ValueError("Incomplete simultaneous beam traces.")
    bays = {"W21": ("X6", "8-10"), "W22": ("X6", "14-16"), "W37": ("X12", "8-10"), "W42": ("X12", "14-16")}
    results = []
    for j, c in enumerate(checks):
        name = c["beam"]
        s = int(c["storey"].removeprefix("Story"))
        line, gap = bays[c["bay"]]
        z = 4 * s - .2 * (int(s >= 13) + int(s == 25)) - 1.5
        opening = f"{line}_Z{z:g}_gap{gap}"
        cage, lintel = cages[opening], lintels[name]
        count, diameter = cage["diagonal_bars"]
        angle = math.radians(cage["diagonal_angle_deg"])
        area = count * math.pi * diameter ** 2 / 4
        vn = 2 * float(design["steel_fy_MPa"]) * area * math.sin(angle) / 1000
        cap = float(cage["design_strength_kN"])
        if (c["bay"] != lintel["bay"] or c["storey"] != lintel["story"]
                or not math.isclose(area, cage["diagonal_provided_mm2"])
                or not math.isclose(vn, float(c["capacity_kN"])) or not math.isclose(cap, lintel["vu_kN"])
                or not math.isclose(cap, .87 * vn) or cap <= 0):
            raise ValueError(f"Different fitted cage or strength for beam {name}.")
        v, n, _, _, moment, _, _ = snap[:, j].T
        # All three channels at the same sample. Never combine independent peaks.
        demand = np.abs(v) + 2 * np.abs(moment) / geom["ln_m"] + np.abs(n) * math.tan(angle)
        k = int(demand.argmax())
        results.append(dict(run=run, beam=name, storey=s, ratio=float(demand[k] / vn),
                            design_ratio=float(demand[k] / cap), time_s=round(float(t[k]), 6),
                            demand_kN=float(demand[k]), nominal_kN=vn, design_kN=cap,
                            V_kN=float(v[k]), N_kN=float(n[k]), M_kNm=float(moment[k]),
                            samples=len(t), opening=opening, bars=count, diameter_mm=diameter,
                            angle_deg=cage["diagonal_angle_deg"]))
    if len({r["opening"] for r in results}) != len(names):
        raise ValueError("Duplicate coupling beam opening.")
    return results


def _other_evidence(folder, refs, beams_out=None):
    """Recheck column, brace and coupling references. All times in seconds from the interval start."""
    folder = Path(folder)
    done = json.loads((folder.parent / "Finished.json").read_bytes())
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    job = identity["job"]
    plan, gate = job["plan"], done["gate"]
    data = folder / "NONLINEAR_RC" / plan["orientation"]
    refmap = {}
    for r in refs:
        key = r["key"]
        if key not in ("column_axial", "brace_compression", "brace_tension", "coupling_shear"):
            continue
        if (key in refmap or r["run"] != job["id"] or folder.name != done["run"] or
                any(str(r.get(k, v)) != str(v) for k, v in (("Layout",job["layout"]), ("Earthquake",plan["event"]),
                     ("Direction",plan["orientation"]), ("Part",plan["peak_part"])))):
            raise ValueError(f"{key} run identity mismatch or duplicate.")
        refmap[key] = r

    out = {}
    index = json.loads((data / "Full_Recorder_Index.json").read_bytes())
    design_raw = (folder / "Reinforcement_Design.json").read_bytes()
    design = json.loads(design_raw)
    if (hashlib.sha256(design_raw).hexdigest() != identity["config"]["expected_reinforcement_sha256"]
            or design["model_sha256"] != job["model_sha256"] or design["table_digest_sha256"] != job["design_table_sha256"]):
        raise ValueError("Different model or bar schedule.")
    if "column_axial" in refmap:
        r = refmap["column_axial"]
        name, storey = str(r["Element"]), int(r["Storey"])
        row, = (c for c in design["frame_map"] if c["kind"] == "COLUMN" and c["member"] == name)
        frame, = row["indices"]
        if 1 + index["storey_of"][str(index["frame_tag_base"] + frame)] != storey:
            raise ValueError("Column storey mismatch.")
        c = design["sections"][row["matched_id"]]
        steel = sum(a for *_, a in json.loads(c["fibres_y_z_mm_area_mm2"]))
        gross = float(c["width_mm"]) * float(c["depth_mm"])
        fck = float(c["fck_MPa"])
        # Same project basis as confined_columns.axial_limit. The gross axial cap uses plain concrete.
        cap = .8 * (.85 * .8 * fck * (gross - steel) + float(design["steel_fy_MPa"]) * steel) / 1000
        ch = f"C{name}_S{storey}_N_kN"
        tr = _trace(data, "Column_Axial_History.csv", [ch], gate)
        i = tr[ch].argmax()
        force = tr[ch][i]
        out[r["key"]] = _compare(r, force, .40 * fck * gross / 1000, force / cap, "Compression / 0.80 P0",
            tr["time_s"][i], f"{force:,.2f} / {cap:,.2f} kN at peak compression, As {steel:,.0f} mm².",
            "Verify factored axial demand, biaxial interaction and restraint separately.",
            "Column_Axial_History.csv + Reinforcement_Design.json")

    envelopes = []
    if "coupling_shear" in refmap or beams_out is not None:
        strength_raw = (folder / "Coupling_Beam_Strength.json").read_bytes()
        if hashlib.sha256(strength_raw).hexdigest() != identity["config"]["coupling_beam_demand_sha256"]:
            raise ValueError("Different coupling strength file.")
        strength = json.loads(strength_raw)
        with (data / "Coupling_Beam_Checks.csv").open(encoding="utf-8-sig", newline="") as f:
            checks = list(csv.DictReader(f))
        envelopes = _beam_envelopes(data, design, strength, index, checks, job["id"], gate)
    if "coupling_shear" in refmap:
        from components.sections.coupling_beam_hinge import PLATEAU_RISE
        r = refmap["coupling_shear"]
        name = str(r["Element"])
        beam, = (x for x in checks if x["beam"] == name)
        transfer, = (x for x in envelopes if x["beam"] == name)
        if beam["storey"] != "Story" + str(r["Storey"]):
            raise ValueError("Coupling storey mismatch.")
        ch, disp = f"L{name}_V_kN", f"L{name}_slip_m"
        tr = _trace(data, "Coupling_Beam_History.csv", [ch, disp], gate)
        i, j = np.abs(tr[ch]).argmax(), np.abs(tr[disp]).argmax()
        length = strength["geometry"]["ln_m"]
        force, rot, limit = abs(tr[ch][i]), float(beam["hinge_rotation_rad"]), float(beam["plateau_rad"])
        if not (math.isclose(rot, abs(tr[disp][j]) / length, rel_tol=1e-6) and
                math.isclose(force, float(beam["shear_kN"]), rel_tol=1e-6) and limit > 0):
            raise ValueError("Hinge force or slip differs from its history.")
        tested = plan["hinge_pinching"] == identity["config"]["coupling_beam_hinge_pinching"] == "TESTED"
        rise = (f"TESTED plateau rise {PLATEAU_RISE:.4%}. " if tested else "")
        out[r["key"]] = _compare(r, force, float(beam["capacity_kN"]), rot / limit, "Hinge rotation / plateau",
            tr["time_s"][i], f"{beam['screen']}. At peak shear {1000*abs(tr[disp][i])/length:.3f} mrad. Peak {1000*rot:.3f} / {1000*limit:.2f} mrad at {tr['time_s'][j]:.5f} s.",
            "Verify physical diagonal shear and anchorage beyond the hinge model.",
            "Coupling_Beam_Checks.csv + Coupling_Beam_History.csv + Member_History.f32")
        out[r["key"]].update({"transfer_" + k: v for k, v in transfer.items()})
        out[r["key"]]["evidence"] += (
            f" {rise}Review 58 sampled V, N, M sensitivity {transfer['ratio']:.5f} nominal, "
            f"{transfer['design_ratio']:.5f} design at {transfer['time_s']:.5f} s. No code decision.")

    braces = [r for k,r in refmap.items() if k.startswith("brace_")]
    if braces:
        recorded = json.loads((data / "Buckling_Braces.json").read_bytes())["braces"]
        channels = {f"B{r['Element']}_{col}" for r in braces for col in ("N_kN", "extension_m")}
        tr = _trace(data, "Brace_History.csv", sorted(channels), gate)
        for r in braces:
            name = str(r["Element"])
            brace, = (x for x in recorded if str(x["source"]) == name)
            if index["storey_of"][str(brace["tag"])] + 1 != int(r["Storey"]):
                raise ValueError("Brace storey mismatch.")
            lim = deformation_limits(brace)
            comp = r["key"] == "brace_compression"
            sign, label = (-1, "Shortening") if comp else (1, "Extension")
            f, d = sign * tr[f"B{name}_N_kN"], 1000 * sign * tr[f"B{name}_extension_m"]
            i, j = f.argmax(), d.argmax()
            threshold, allowed = (lim["buckling_mm"], lim["shortening_mm"]) if comp else (lim["yield_mm"], lim["extension_mm"])
            beyond = max(0., d[j] - threshold)
            out[r["key"]] = _compare(r, f[i], brace["buckling_kN" if comp else "yield_kN"], beyond / allowed,
                label + " beyond " + ("buckling" if comp else "yield"), tr["time_s"][i],
                f"{d[i]:.2f} mm at peak force. Peak {d[j]:.2f} mm at {tr['time_s'][j]:.5f} s, {beyond:.2f} / {allowed:.2f} mm beyond {threshold:.2f} mm.",
                "Check gussets, receiver forces and cyclic fracture separately.",
                "Brace_History.csv + Buckling_Braces.json")
    if beams_out is not None:
        beams_out.extend(envelopes)
    return out


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verified_case(queue, run, refs):
    from components.nonlinear_time_history import bar_pack

    _require(re.fullmatch(r"OutriggerBeamsT3_M[0-6]_[A-Za-z0-9-]+_(XY|YX)_ULS_[0-9]+", run), "case name")
    root = queue / "Runs" / run
    folder = root / run.removeprefix("OutriggerBeamsT3_")
    finished = _read(root / "Finished.json")
    identity = _read(root / "Identity.json")
    captured = _read(root / "Capture.json")
    job, binding, gate = identity["job"], identity["binding"], finished["gate"]
    receipt = folder / "SignedCuts/Receipt.json"
    design = _read(folder / "Reinforcement_Design.json")
    published = _read(queue / "Published" / ("final_" + folder.name.replace("_ULS_", "_") + ".json"))["archive"]
    _require(_digest(root / "Identity.json") == finished["identity_sha256"]
             and folder.name == finished["run"] and binding["job"] == job["id"] == run
             and _digest(receipt) == captured["receipt_sha256"]
             and binding == captured["binding"] == _read(receipt)["identity"]
             and int(published["states"]) == gate["accepted_states"] == captured["states"]
             and gate["accepted_channels_finite"] and gate["time_monotonic"], "identity or completion gate")
    plan = job["plan"]
    history = folder / "NONLINEAR_RC" / plan["orientation"] / "Member_History.f32"
    _require(_digest(history) == published["member_sha256"] == finished["member_sha256"], "member file")
    _require(design["config_sha256"] == job["config_sha256"] == binding["config_sha256"]
             and design["model_sha256"] == job["model_sha256"] == binding["model_sha256"] == published["model"]
             and design["mechanical_frame_sha256"] == job["frame_sha256"]
             and design["table_digest_sha256"] == job["design_table_sha256"], "installed design")
    _require(plan["column_core"] == plan["beam_core"] == "CONFINED" and plan["wall_boundaries"] == "ALL_ENDS"
             and plan["hinge_pinching"] == "TESTED" and plan["peak_window"]
             and all(w["fck_MPa"] == 45 for w in design["walls"]) and design["steel_fy_MPa"] == 550, "material basis")
    bars = "latest" if bar_pack.bar_set(folder) == "second" else "earlier"
    for ref in refs:
        _require(ref["model"] == published["model"] and ref["archive"] == published["sha256"]
                 and (ref["Bars"], ref["Layout"], ref["Earthquake"], ref["Direction"], ref["Part"]) ==
                 (bars, job["layout"], plan["event"], plan["orientation"], str(plan["peak_part"]))
                 and ref["start"] == binding["start_s"] and ref["length"] == binding["duration_s"], "publication")
        _near(float(ref["demand"]) / float(ref["limit"]), ref["use"], "reference D/C")
    return folder, dict(archive=published["sha256"], page=refs[0]["page"], model=published["model"],
                        identity=finished["identity_sha256"], members=finished["member_sha256"],
                        cuts=finished["cuts"]["data_sha256"], states=captured["states"], bars=bars)


def _write(folder, name, records):
    columns = list(dict.fromkeys(k for r in records for k in r))
    path = folder / name
    with path.open("w", encoding="utf-8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    return _digest(path)


def _reuse(prior, data, selected):
    """Reuse only whole, verified sets matching the current pages and installed schedules."""
    from components.ui import run_checks

    if prior is None:
        return [], [], [], {}, {}
    manifest = prior / "Manifest.json"
    _require(manifest.is_file(), "missing prior manifest")
    snapshot = _read(manifest)
    runs = snapshot["runs"]
    _require(runs and runs.keys() <= selected.keys(), "unmatched prior run")
    tables = [run_checks._verified(f + ".csv", prior) for f in ("Reviewed", "Piers", "Coupling", "Columns")]
    _require(all(tables) and snapshot == _read(manifest), "prior snapshot changed or incomplete")
    reviewed, piers, beams, axial = tables
    flags = [r.copy() for name in runs for r in selected[name]]
    _require(len(flags) == len(reviewed) == len({(r["run"], r["key"]) for r in flags}), "prior comparisons")
    for ref in run_checks._attach(flags, reviewed):
        info = runs[ref["run"]]
        _require("review" in ref and info["bars"] == ref["Bars"] and
                 all(info[k] == ref[k] for k in ("model", "page", "archive")), "prior reference changed")
    for group, key, n in ((piers, "pier", 225), (beams, "beam", 100)):
        members = {name: set() for name in runs}
        for row in group:
            _require(row["run"] in runs and row[key], "unknown prior member")
            members[row["run"]].add(row[key])
        _require(len(group) == n * len(runs) and all(len(ids) == n for ids in members.values()), "prior member count")
    columns = {r["run"]: r for r in run_checks.column_evidence(data, recorded=axial)}
    _require(len(columns) == len(axial) and runs.keys() <= columns.keys(), "prior column sample")
    return reviewed, piers, beams, runs, columns


def build(queue, pages, target, *, prior=None):
    """Use only closed, published intervals. [REF docs/validation/20261231_FINAL_RUNS/README.md]"""
    from components.ui import size_results, run_checks
    from column_replay import replay

    selected = {}
    data = size_results.read(pages / "Sizes")
    refs = run_checks._references(data, pages / "Runs")
    for ref in refs:
        if ref["use"] > 1:
            selected.setdefault(ref["run"], []).append(ref)
    _require(selected, "no matching references")
    _require(prior is None or prior.resolve() != target.resolve(), "stage separately from prior snapshot")
    reviewed, piers, beams, provenance, previous = _reuse(prior, data, selected)
    for name, flags in sorted(selected.items()):
        if name in provenance:
            info = provenance[name]
            _require(re.fullmatch(r"OutriggerBeamsT3_M[0-6]_[A-Za-z0-9-]+_(XY|YX)_ULS_[0-9]+", name),
                     "prior case name")
            done = _read(queue / "Runs" / name / "Finished.json")
            _require((info["identity"], info["members"], info["cuts"], info["states"]) ==
                     (done["identity_sha256"], done["member_sha256"], done["cuts"]["data_sha256"],
                      done["gate"]["accepted_states"]), "prior completion receipt")
            continue
        folder, info = _verified_case(queue, name, flags)
        walls, headers = [], []
        matched = _wall_evidence(folder, flags, walls) | _other_evidence(folder, flags, headers)
        _require(len(walls) == 225 and len(headers) == 100, "incomplete member set")
        _require(len(matched) == len(flags) and set(matched) == {r["key"] for r in flags}, "unmatched check")
        provenance[name] = info
        for ref in sorted(flags, key=lambda r: r["key"]):
            row = {k: ref[k] for k in ("run", "key", "Bars", "Element", "Storey", "use", "page", "archive", "model")}
            checked = matched[ref["key"]]
            _require(0 <= checked["time_s"] <= ref["length"] + 1e-7 and
                     math.isfinite(checked["ratio"]) and checked["ratio"] >= 0, "invalid matched evidence")
            reviewed.append(row | checked)
        piers.extend(dict(run=name, **row) for row in walls)
        beams.extend(headers)
    columns = replay(queue.resolve().parents[2], pages / "Sizes", verified=previous)
    target.mkdir(parents=True, exist_ok=True)
    hashes = {name: _write(target, name, records) for name, records in
              (("Reviewed.csv", reviewed), ("Piers.csv", piers), ("Coupling.csv", beams), ("Columns.csv", columns))}
    (target / "Manifest.json").write_text(json.dumps(dict(version=1, files=hashes, runs=provenance),
                                                     sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return len(provenance), len(reviewed), len(piers), len(beams)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Review saved, published Trial 3 histories without running a solver.")
    parser.add_argument("queue", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--prior", type=Path, help="Verified evidence to carry forward into a separate target")
    here = Path(__file__).resolve().parent
    arguments = parser.parse_args()
    print(build(arguments.queue, here / "QuickResults", arguments.target, prior=arguments.prior))
