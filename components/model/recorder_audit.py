"""Read checked combination actions and separate history snapshots without touching the solver.

[REF docs/source/components/model/recorder_audit.py.md]
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.model.linear_layout_matrix import check
from components.model.outrigger_layout import PRESETS
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE, action_block as _block

FRAME = ("P_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")
WALL = ("P_kN", "V_in_kN", "V_out_kN", "T_kNm", "M_in_kNm", "M_out_kNm")
# Each host replaced by a purely viscous device has no elastic steel action.
BRACES = dict(M0=0, M1=20, M2=0, M3=56, M4=36, M5=112, M6=72)


def _inventory(keys, layout, wall):
    groups = defaultdict(list)
    for i, key in enumerate(keys):
        groups[key[1 if wall else 2]].append(i)
    if wall:
        check(len(keys) == 950 and len({k[0] for k in keys if k[1] == "PIER"}) == 225 and
              len({k[0] for k in keys if k[1] == "COUPLING_BEAM"}) == 100, "Incomplete opening cuts")
        faces = defaultdict(set)
        for k in keys:
            faces[k[:-1]].add(k[-1])
        check(all(cuts == ({"BOTTOM", "TOP"} if k[1] == "PIER" else {"LEFT", "RIGHT"})
                  for k, cuts in faces.items()), "Missing wall or coupling face")
    else:
        tags = {(k[1], k[-1]) for k in keys}
        check(len(tags) == len(keys) and all((tag, end) in tags for tag, _ in tags for end in ("I+", "J-")),
              "Missing or duplicate frame ends")
        expected = {"BEAM": 6600, "COLUMN": 900, "BRACE": 2 * BRACES[layout]}
        check({k: len(v) for k, v in groups.items()} == {k: v for k, v in expected.items() if v},
              f"Check installed segments in {layout}")
    return {k: np.array(v) for k, v in groups.items()}


class ActionRanges:
    """Keep both signed bounds for each cut during the existing audit pass.

    [REF docs/source/components/model/recorder_audit.py.md]
    """

    def __init__(self):
        self.groups = {}

    def add(self, state, method, case, axes, values):
        """[REF docs/source/components/model/recorder_audit.py.md]"""
        key = state, method, axes
        if key not in self.groups:
            self.groups[key] = ([], values.copy(), values.copy(),
                                np.zeros(values.shape, dtype=int), np.zeros(values.shape, dtype=int))
        names, low, high, ilow, ihigh = self.groups[key]
        ilow[values < low] = len(names)
        ihigh[values > high] = len(names)
        np.minimum(low, values, out=low)
        np.maximum(high, values, out=high)
        names.append(case)

    def rows(self, axes, keys):
        """[REF docs/source/components/model/recorder_audit.py.md]"""
        labels = (("member", "kind", "z_low_m", "z_high_m", "length_m", "thickness_m", "material", "cut")
                  if axes == WALL else ("member", "tag", "kind", "section", "station_m", "cut"))
        for (state, method, group), (names, low, high, ilow, ihigh) in self.groups.items():
            if group != axes:
                continue
            for i, k in enumerate(keys):
                row = dict(state=state, method=method, **dict(zip(labels, k, strict=True)))
                for j, channel in enumerate(axes):
                    for end, block, index in (("min", low, ilow), ("max", high, ihigh)):
                        field = channel + "_" + end
                        row[field] = float(block[i, j])
                        row[field + "_case"] = names[index[i, j]]
                yield row


def pin_cuts(frames, legs, keys):
    """Map each proposed inverted V to the incident frame ends, including both apex cuts.

    [REF docs/source/components/model/recorder_audit.py.md]
    """
    incident, apex, pins = defaultdict(set), defaultdict(list), {}
    for leg in legs:
        a, b = leg["node_i"], leg["node_j"]
        apex[b].append(a)
        for node in (a, b):
            incident[node].add(str(leg["source_frame"]))
    for i, key in enumerate(keys):
        tag = int(key[1]) - FRAME_SOLVER_TAG_BASE
        check(0 <= tag < len(frames), "Unknown frame tag")
        frame = frames[tag]
        check((str(frame["object"]), frame["category"]) == (key[0], key[2]), "Frame and cut disagree")
        node = frame["nodes"][{"I+": 0, "J-": 1}[key[-1]]]
        if node in incident:
            pins[i] = dict(node=node, connection="Apex" if node in apex else "Lower",
                           hosts=" / ".join(sorted(incident[node])))
    for b, ends in apex.items():
        beams = defaultdict(set)
        for i, pin in pins.items():
            if pin["node"] == b and keys[i][2] == "BEAM":
                beams[keys[i][0]].add(keys[i][-1])
        check(len(ends) == len(set(ends)) == 2 and b not in ends and len(incident[b]) == 2 and
              any(faces == {"I+", "J-"} for faces in beams.values()), f"Check inverted-V apex {b}")
    check({p["node"] for p in pins.values()} == set(incident), "Missing frame cut at a damper connection")
    return pins


def _save_ranges(out, layout, tables, ranges, inventory):
    from components.model.damper_hosts import review_path, trial_hosts
    from components.model.outrigger_layout import MODEL, CONFIG
    from components.shared.file_hashing import sha256_file

    folder = out.parent.parent / layout
    model, config = sha256_file(folder / MODEL), sha256_file(folder / CONFIG)
    sources = [r for r in tables["Sources"] if r["layout"] == layout]
    check(len(sources) == 4 and all((r["model"], r["config"]) == (model, config) for r in sources),
          f"Source changed during review of {layout}")
    pins = {}
    if layout in ("M2", "M4", "M6"):
        from components.model.damper_hosts import require_hosts
        settings = _read(folder / CONFIG)
        hosts = (trial_hosts(folder, model, config, settings) if settings.get("core_trial")
                 else require_hosts(folder, model_sha256=model, config_sha256=config,
                                    layout=settings["outrigger_layout"])["frames"])
        review = _read(review_path(folder, model))
        legs = review["proposed"]
        check(len(legs) == len(hosts) == (40 if layout == "M6" else 20), "Incomplete FVD register")
        pins = pin_cuts(_read(folder / MODEL)["frames"], legs, inventory[FRAME])
    for axes, label in ((FRAME, "Frames"), (WALL, "Walls")):
        path = out / f"{layout}_{label}.csv"
        keys = inventory[axes]
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            count = 0
            for row in ranges.rows(axes, keys):
                if not count:
                    writer = csv.DictWriter(stream, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                i = count % len(keys)
                if axes == FRAME and i in pins:
                    tables.setdefault("PinActions", []).append(dict(layout=layout, **pins[i], **row))
                count += 1
        families = {(s, m) for s, m, group in ranges.groups if group == axes}
        check(families == {("ULS", "Gravity"), ("ULS", "ESM"), ("SLS", "ESM"),
                           ("ULS", "MRSM"), ("SLS", "MRSM")}, f"Missing load family for {layout}")
        tables.setdefault("SectionRanges", []).append(dict(layout=layout, group=label, cuts=len(keys),
            rows=count, model=model, config=config, file=str(path.resolve())))


def linear(tables, out=None):
    """Trace six extrema to source cuts. [REF docs/source/components/model/recorder_audit.py.md]"""
    peaks, diagrams = [], []
    for layout in PRESETS:
        cases = [r for r in tables["Combinations"] if r["layout"] == layout and r["file"]]
        check(len(cases) == len({c["case"] for c in cases}) == 49, f"{layout} needs 49 solved combinations")
        inventory, groups, maxima = {}, {}, {}
        ranges = ActionRanges()
        for c in cases:
            case = c["case"]
            method = "Gravity" if case == "ULS_GRAVITY" else case.split("_")[0]
            frame = "Native_Member_" + ("Component_Envelopes" if method == "MRSM" else "Actions") + ".csv"
            for filename, axes in ((frame, FRAME), ("Native_Wall_Section_Actions.csv", WALL)):
                path = Path(c["file"]).with_name(filename)
                keys, values = _block(path, case, axes, inventory.get(axes))
                if out is not None:
                    ranges.add(c["state"], method, case, axes, values)
                if axes not in inventory:
                    inventory[axes] = keys
                    groups[axes] = _inventory(keys, layout, axes == WALL)
                for kind, indices in groups[axes].items():
                    where = indices[np.abs(values[indices]).argmax(axis=0)]
                    for j, channel in enumerate(axes):
                        index = layout, c["state"], method, kind, channel
                        i = where[j]
                        value = float(values[i, j])
                        if index not in maxima or abs(value) > abs(maxima[index]["signed"]):
                            k = keys[i]
                            maxima[index] = dict(zip(("layout", "state", "method", "component", "channel"), index),
                                                 signed=value, member=k[0], tag="" if axes == WALL else k[1],
                                                 station_or_z_m=float(k[2] if axes == WALL else k[4]), cut=k[-1],
                                                 case=case, file=str(path))
                    if method == "Gravity" and kind == "BEAM":
                        # Keep every station of one real signed static case, including shear jumps.
                        member = keys[where[4]][0]
                        line = [i for i in indices if keys[i][0] == member]
                        for i in sorted(line, key=lambda n: (float(keys[n][4]), keys[n][-1] == "I+")):
                            diagrams.append(dict(layout=layout, case=case, member=member, tag=keys[i][1],
                                                 x_m=float(keys[i][4]), cut=keys[i][-1], **dict(zip(FRAME, values[i]))))
        peaks.extend(maxima.values())
        if out is not None:
            _save_ranges(out, layout, tables, ranges, inventory)
    return peaks, diagrams


def station_peaks(files):
    """Check direct gravity and six MRSM cases per state. [REF docs/source/components/model/recorder_audit.py.md]"""
    axes = {
        "Member_Actions": ("N_kN", *FRAME[1:]),
        "Wall_Pier_Actions": ("N_kN", "V_X_kN", "V_Y_kN", "T_kNm", "M_X_kNm", "M_Y_kNm"),
        "Coupling_Beam_Actions": tuple(f"{q}_{end}_{unit}" for end in ("left", "mid", "right")
                                       for q, unit in (("N", "kN"), ("V", "kN"), ("V_out", "kN"),
                                                       ("T", "kNm"), ("M", "kNm"), ("M_out", "kNm")))}
    expected = {(layout, state, case, channel) for layout in PRESETS for channel in axes
                for state, case in [("Gravity", "1D + 1L"), *((s, f"MRSM {a} {e}") for s in ("ULS", "SLS")
                                    for a in "XY" for e in ("E0", "Eplus", "Eminus"))]}
    for source in files:
        kind = source["channel"]
        if kind not in axes:
            continue
        layout, state, case = (source[k] for k in ("layout", "state", "case"))
        key = layout, state, case, kind
        check(key in expected, f"Unexpected or repeated recorder {key}")
        expected.remove(key)
        path = Path(source["file"])
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            header = next(reader)
            rows = list(reader)
        check(set(axes[kind]) <= set(header), f"Re-run {key} for all six actions")
        cols = [header.index(k) for k in axes[kind]]
        identity = (["GRAVITY", "GRAVITY_1.0D_1.0L", "SERVICE_UNFACTORED"] if state == "Gravity"
                    else ["MRSM", case[5:].replace(" ", "_"), state])
        check(rows and all(r[:3] == identity for r in rows), f"Mixed source cases in {path}")
        values = np.array([[r[c] for c in cols] for r in rows], dtype=float)
        check(np.isfinite(values).all(), f"Nonfinite forces in {path}")
        groups = defaultdict(list)
        for i, row in enumerate(rows):
            if kind == "Member_Actions":
                groups[row[6]].append(i)
            elif kind == "Wall_Pier_Actions":
                groups[row[5]].append(i)
            else:
                groups["COUPLING_BEAM"].append(i)
        sizes = {"BEAM": 16500, "COLUMN": 2250, "BRACE": 5 * BRACES[layout], "PIER": 150,
                 "PIER_WALL_LINE": 400, "COUPLING_BEAM": 100}
        required = {"Member_Actions": {"BEAM", "COLUMN"} | ({"BRACE"} if BRACES[layout] else set()),
                    "Wall_Pier_Actions": {"PIER", "PIER_WALL_LINE"}, "Coupling_Beam_Actions": {"COUPLING_BEAM"}}
        check(groups.keys() == required[kind], f"Missing component in {path}")
        for group, ids in groups.items():
            check(len(ids) == sizes[group], f"Check {group} inventory in {path}")
            indices = np.asarray(ids)[np.abs(values[ids]).argmax(axis=0)]
            for j, index in enumerate(indices):
                row = dict(zip(header, rows[index]))
                yield dict(layout=layout, state=state, case=case, component=group, stations=len(ids),
                           channel=axes[kind][j], value=float(values[index, j]),
                           member=row.get("source_object", row.get("object", row.get("set"))),
                           tag=row.get("solver_tag"), station_m=row.get("source_station_m"),
                           storey=row.get("storey"), face=row.get("cut"), file=str(path))
    check(not expected, f"Missing {len(expected)} direct files")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _peak(run, group, members, channels, values, time, file):
    check(np.isfinite(values).all(), "Nonfinite history in " + str(file))
    for j, channel in enumerate(channels):
        block = values[:, :, j]
        i, k = np.unravel_index(np.abs(block).argmax(), block.shape)
        yield dict(run=run, group=group, channel=channel, count=len(members), member=members[k],
                   signed=float(block[i, k]), time_s=None if time is None else float(time[i]), file=str(file))


def _accepted(folder, run, through):
    hinges = folder / "Coupling_Beam_History.csv"
    if hinges.is_file():
        with hinges.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            header = next(reader)
            raw = np.array([row for row in reader if len(row) == len(header) and float(row[0]) <= through], float)
        members = [k.split("_")[0] for k in header[1::2]]
        check(raw.size and header[1:] == [m + suffix for m in members for suffix in ("_V_kN", "_slip_m")],
              "Check hinge columns")
        yield from _peak(run, "Hinge steps", members, ["V_kN", "slip_m"],
                         raw[:, 1:].reshape(len(raw), -1, 2), raw[:, 0], hinges)
    path = folder / "Device_Accepted_Step_History.csv"
    if path.is_file():
        peaks = {}
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                if r["device_kind"] != "FVD" or float(r["time_s"]) > through:
                    continue
                for name in ("relative_displacement_m", "relative_velocity_m_s", "signed_force_kN"):
                    value = float(r[name])
                    check(np.isfinite(value), "Nonfinite damper action")
                    key = r["element_tag"], name
                    if key not in peaks or abs(value) > abs(peaks[key]["signed"]):
                        peaks[key] = dict(run=run, group="FVD demand", channel=name, count=1, member=key[0],
                                          signed=value, time_s=float(r["time_s"]), file=str(path))
        yield from peaks.values()


def _elastic(folder, index, label, tables):
    inputs, result = (_read(folder / f) for f in ("Inputs.json", "Completed.json"))
    plan = inputs["plan"]
    check(result["status"] == "COMPLETED_FULL_RECORD" and result["level"] == "ELASTIC_TOWER" and
          index["status"] == "COMPLETE" and result["model_sha256"] == inputs["model_sha256"] and
          all(result[k] == plan[k] for k in ("event", "level", "orientation", "limit_state")) and
          abs(result["record_s"] - result["accepted_s"]) < 1e-6 and
          result["accepted_steps"] + 1 == index["samples"], "Unmatched elastic history")
    info = dict(run=label, orientation=result["orientation"], through_s=result["accepted_s"],
                target_s=result["record_s"], scope="Full elastic tower", status=index["status"],
                model=result["model_sha256"], unread=len(index["unread_elements"]), file=str(folder / "Completed.json"),
                event=result["event"], state=result["limit_state"], method=result["method"])
    for axis in "XY":
        info[axis + "_drift_pct"] = 100 * result["drift_screen"][axis]["ratio"]
        info[axis + "_base_kN"] = result["base_shear_peak_kN"][axis]
    if tables is not None:
        for key, source in (("devices", "device_peaks"), ("floors", "storey_peaks")):
            tables[key].extend(dict(run=label, orientation=result["orientation"], **r) for r in result[source])
    return info


def snapshot(folder, label, states=None, checks=None):
    """Read an independent, possibly partial run. [REF docs/source/components/model/recorder_audit.py.md]"""
    from components.nonlinear_time_history.member_histories import SavedHistories
    folder = Path(folder).resolve()
    path = folder / "Full_Recorder_Index.json"
    index = _read(path)
    if (folder / "Completed.json").is_file() and (folder / "Inputs.json").is_file():
        info = _elastic(folder, index, label, checks)
        return info, list(_native(folder, index, label))
    perf = _read(folder / "Transient_Performance.json")
    binding = folder / "Material_Model_Binding.json"
    model = _read(binding).get("source_model_sha256") if binding.is_file() else "Unverified"
    target = float(perf["target_time_s"])
    through = min(float(index["through_s"]), float(perf["physical_time_s"]))
    check(0 < through <= target + 1e-6, "Check history timing")
    info = dict(run=label, orientation=folder.name, through_s=through, target_s=target,
                scope="Partial" if through < target - 1e-6 else "Duration reached, verify solver",
                status=index["status"], model=model, unread=len(index["unread_elements"]),
                gaps=len(index["unavailable_responses"]) if "unavailable_responses" in index else "Not logged",
                file=str(path))
    rows = []
    if (folder / "Member_History_Index.json").is_file():
        data = SavedHistories(folder)
        time = data.time
        check(len(time) and np.isfinite(time).all() and np.all(np.diff(time) > 0), "Invalid sample times")
        size = np.searchsorted(time, through + 1e-6, side="right")
        check(size > 0, "No member samples in checkpoint")
        info["sample_end_s"] = float(time[size - 1])
        design = folder / "Designed_Reinforcement_In_Model.json"
        if states is not None and design.is_file():
            from components.nonlinear_time_history.material_states import members
            data.data, data.time = data.data[:size], time[:size]
            material = members(data, _read(design))
            states.extend(dict(run=label, **r) for r in material)
            info["state_records"] = len(material)
            info["beam_biaxial"] = any("KZ_I" in g["channels"] and g["category"] == "BEAM" for g in data.index["groups"])
        for g in data.index["groups"]:
            names, channels, values = data.group(g["category"])
            tags = g.get("tags", [""] * len(names))
            labels = [f"{n} [{t}]" if t else n for n, t in zip(names, tags)]
            rows.extend(_peak(label, g["category"], labels, channels, values[:size], time[:size],
                              folder / "Member_History_Index.json"))
    rows.extend(_accepted(folder, label, through))
    parent = folder.parents[1]
    if checks is not None and folder.parent.name == "NONLINEAR_RC" and (parent / "Nonlinear_RC_Config.json").is_file():
        from components.nonlinear_time_history.damped_outrigger import partial_checks
        plan = _read(parent / "Inputs.json")["plan"]
        check(plan["orientation"] == folder.name, "Wrong orientation for this history")
        result = partial_checks(parent, save=False)
        check(result["model_sha256"] == model, "Mismatched history materials")
        info["event"] = plan.get("event", "")
        sections = folder / "Wall_Pier_Section_Forces.json"
        if sections.is_file():
            info["pier_checkpoint_s"] = _read(sections)["through_s"]
        info["state"] = plan["limit_state"]
        info["pier_over"] = result["summary"]["pier_screens"].get("STRESS_ABOVE_LIMIT", 0)
        info["hinges_at_yield"] = sum(r["screen"] != "NOT_YIELDED" for r in result["coupling_beams"])
        for name in ("piers", "coupling_beams"):
            checks[name].extend(dict(run=label, **r) for r in result[name])
    rows.extend(_native(folder, index, label))
    check(_read(path)["through_s"] == index["through_s"], "Checkpoint changed during export. Retry this snapshot.")
    return info, rows


def _native(folder, index, label):
    for group in index["native"]:
        file = folder / group["file"]
        check(file.parent == folder and file.suffix == ".out", "Invalid recorder path")
        native = np.loadtxt(file, ndmin=2)
        tags, channels = group["tags"], group["channels"]
        check(native.shape == (3, len(tags) * len(channels)) and np.isfinite(native).all(), "Incomplete envelope " + str(file))
        yield from _peak(label, file.stem, tags, channels, native[:2].reshape(2, len(tags), -1), None, file)
