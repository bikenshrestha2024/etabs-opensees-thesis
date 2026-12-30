"""Offline comparison of the first T1 bars and L5R40, M5 Gorkha XY only.
Run from the checkout, Python 3.12 -B compare49.py ../outputs.
Uses Study42 channel inventory and Study45 member / signed cut conventions.
Reads frozen research evidence only. No solve, queue, GUI or file writes.
"""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from unittest.mock import patch

if not __debug__:
    raise RuntimeError("Enable assertion checks")
sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"

BASE = "L5R40"
FIRST = "OutriggerBeamsT1"
RUN = "M5_Gorkha_XY_ULS_1"
STUDIES = {
    BASE: (
        "Study42/Trials",
        "8b23c5aaad56208779b8b8ca0081c2dfcef6376a9aa0be209b8e7fc13635072c",
        "Study42/Adapter/L5R40",
        "4de4843e0aa1ec03127ac3ca0720cd39da1b8b2b0c20a34f38433458a31a7730",
    ),
    FIRST: (
        "OutriggerBeams/T1/Nonlinear",
        "14210df9701eff33788b37cfe7d6b0a17589f090d11b5299600941c8f0e154fe",
        "OutriggerBeams/T1/Nonlinear/Bars",
        "d6c5bcd6317a157ce0a47e92f2eec10c92066562c247dc1aca54176965ca1a59",
    ),
}
DIFFER = {
    "expected_model_sha256",
    "expected_reinforcement_sha256",
    "coupling_beam_demand_sha256",
    "expected_boundary_sha256",
}
PATHS = {
    "model_folder",
    "wall_boundary_manifest",
    "reinforcement_design",
    "live_control_folder",
    "x_path",
    "y_path",
    "output_dir",
}
SCOPE = (
    "Short diagnostic only. T1 uses the first bars, distinct from the common set. "
    "A change to several assignments cannot isolate one parameter. No design release."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path, expected=None):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    require(expected is None or digest == expected, f"Digest mismatch for {path.name}")
    return digest


def read(path, expected=None):
    if expected is not None:
        sha(path, expected)
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def input_card(root, study, digest):
    identity = read(root / "Identity.json", digest)
    job = identity["job"]
    run = root / RUN
    card = read(run / "Inputs.json", identity["binding"]["inputs_sha256"])
    plan = job["plan"]
    require(job["id"] == root.name == study + "_" + RUN and job["study"] == study, "Wrong study")
    require(
        plan == card["plan"]
        and job["layout"] == card["layout"] == "M5"
        and card["devices"] == []
        and job["plate_schedule_mm"] == [55] * 5 + [36] * 20,
        "Wrong M5 device, plate or analysis setting",
    )
    require(
        (
            plan["event"],
            plan["orientation"],
            plan["limit_state"],
            plan["peak_part"],
            plan["start_s"],
            plan["duration_s"],
            plan["dt_s"],
            plan["tolerance"],
        )
        == ("Gorkha", "XY", "ULS", 1, 41.785, 7.5, 0.0025, 1e-7),
        "Wrong interval",
    )
    config = read(run / "Nonlinear_RC_Config.json")
    frozen = identity["config"]
    require(
        config.keys() - frozen.keys() == PATHS
        and {k: v for k, v in config.items() if k not in PATHS} == frozen,
        "Analysis configuration changed",
    )
    for file, key in (
        ("Reinforcement_Design", "expected_reinforcement_sha256"),
        ("Wall_Boundary_Zones", "expected_boundary_sha256"),
        ("Coupling_Beam_Strength", "coupling_beam_demand_sha256"),
    ):
        sha(run / (file + ".json"), frozen[key])
    for kind, key in (("Data", "model_sha256"), ("Config", "config_sha256")):
        require(job[key] == card[key] == identity["binding"][key], "Input mismatch")
        sha(run / "NONLINEAR_RC/isolated_model" / f"OpenSees_Complete_Model_{kind}_V118.json", job[key])
    for axis, record, component in zip("xy", card["records"], "AB", strict=True):
        require(
            record["component"] == component
            and record["event"] == "Gorkha"
            and record["source_sha256"] == job[f"source_{axis}_sha256"],
            "Wrong motion",
        )
        sha(Path(config[axis + "_path"]), record["source_sha256"])
    return identity, card


def paired(identity):
    (a, ca), (b, cb) = identity
    require(ca["plan"] == cb["plan"] and ca["records"] == cb["records"], "Motions or settings differ")
    for key in ("solver_sha256", "engine_sha256", "cuts", "actions_per_cut"):
        require(a[key] == b[key], "Solver or recorder mismatch")
    for key in ("motion_x_sha256", "motion_y_sha256", "intervals_sha256"):
        require(a["job"][key] == b["job"][key], "Different excitation or interval")
    require(
        {k: v for k, v in a["config"].items() if k not in DIFFER}
        == {k: v for k, v in b["config"].items() if k not in DIFFER},
        "Unmatched settings",
    )


def pending(roots):
    missing = []
    for study, root in roots.items():
        require(
            not any(
                (directory / f).exists()
                for directory in (root, root / RUN)
                for f in ("Failed.json", "Error.json")
            ),
            "Failed " + study,
        )
        if not (root / "Finished.json").is_file():
            missing.append(study)
    return missing


def finish_check(end, identity, folder, data):
    gate = end["gate"]
    done = read(folder / "Completed.json", end["completed_sha256"])
    summary = read(data / "Case_Summary.json")
    d = summary["diagnostics"]
    plan = identity["job"]["plan"]
    require(
        end["run"] == folder.name
        and done["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
        and done["devices"] == 0
        and summary in done["summary"]["cases"]
        and summary["model_sha256"] == identity["job"]["model_sha256"],
        "Wrong completion",
    )
    require(
        gate == summary["completion_gate"] == read(data / "Accepted_History_Completion_Gate.json")
        and gate["status"] == "TRUNCATED_DIAGNOSTIC"
        and gate["accepted_channels_finite"] is True
        and gate["time_monotonic"] is True
        and gate["full_record_completed"] is False
        and abs(gate["achieved_time_s"] - plan["duration_s"]) < 1e-8
        and summary["record_start_s"] == plan["start_s"]
        and d["accepted_test_tolerance"] == 1e-7
        and not d.get("relaxed_tolerance_steps")
        and d["final_relaxed_tolerance"] is None
        and read(data / "Energy_Balance.json")["status"] == "PASS",
        "Incomplete, nonfinite, relaxed or invalid energy history",
    )
    sha(data / "Member_History.f32", end["member_sha256"])
    return summary


def module(name, path, digest):
    sha(path, digest)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def prepare(output):
    global np, audit, cuts, rd, rt, result_book, rc, read_peaks
    sys.path.insert(0, str(Path.cwd()))
    import psutil

    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    require(psutil.virtual_memory().available > 4.25 * 2**30, "Defer until more memory is available")
    import numpy as np

    audit = module(
        "trial_inventory",
        output / "Study42/Trials/audit_channels.py",
        "ef0ab089ddd21d1e7f45e631ed621c6abe7468030b3bc23b5daafd447665b9e1",
    )
    cuts = module(
        "cut_review",
        output / "Study45/CutCheck/cuts45.py",
        "6d16de61ec322c2ba0d8e41c89a853f9937b6fd33a4a3e1b007293bba9ed227b",
    )
    cuts.BASE = output
    from components.nbc105 import rc_section_design as rc
    from components.nonlinear_time_history import record_demands as rd, result_book, report_tables as rt
    from components.nonlinear_time_history.full_recorders import read_peaks

    require(not any(n.startswith("openseespy") for n in sys.modules), "Unexpected solver dependency")


def inventory(data):
    audit_log = audit.Audit(data)
    for check in ("gate", "catalog", "members", "native", "piers", "history", "devices"):
        getattr(audit_log, check)()
    require(
        not any(r["status"] in {"UNAVAILABLE", "PARTIAL", "SIGN OPEN", "ERROR"} for r in audit_log.cover),
        "Channel inventory incomplete",
    )
    return audit_log.time


def layers(fibres, h):
    """Use simultaneous layers of longitudinal bars on each face.
    Side bars occur as pairs near mid-depth in these frozen schedules.
    """
    zs = defaultdict(list)
    for y, z, a in fibres:
        require(math.isfinite(y + z + a) and a > 0 and abs(z) < h / 2, "Invalid fibre")
        zs[z].append(a)
    side = {z for z in zs if abs(z) < h / 3}
    main = sorted(set(zs) - side)
    require(
        len(side) == 3
        and all(len(zs[z]) == 2 for z in side)
        and all(abs(z) > h / 3 and len(zs[z]) >= 2 for z in main),
        "Unrecognised side or main bar arrangement",
    )
    faces = []
    for sign in (-1, 1):
        bars = [(abs(z), sum(zs[z])) for z in main if sign * z > 0]
        require(1 <= len(bars) <= 2, "Missing or unsupported layer count")
        area = sum(a for z, a in bars)
        faces.append((h / 2 + sum(z * a for z, a in bars) / area, area))
    return faces


NAMES = dict(Columns="Column", Beams="Beam", Walls="Shear wall", Braces="Brace", Storeys="Storey")
NAMES.update({"Coupling beams": "Coupling beam", "Steel plates": "Steel plate", "Dampers": "FVD"})


def sections(schedule):
    dims, limits = {}, {}
    for group in schedule["frame_map"]:
        row = schedule["sections"][group["matched_id"]]
        b, h, fc, link, pitch, legs = (
            float(row[k]) for k in ("width_mm", "depth_mm", "fck_MPa", "link_mm", "pitch_mm", "legs_y")
        )
        assert fc == 45 and group["kind"] == row["kind"]
        fibres = json.loads(row["fibres_y_z_mm_area_mm2"])
        rate = legs * rc.bar_area(link) / pitch
        if group["kind"] == "BEAM":
            faces = layers(fibres, h)
        else:
            assert group["kind"] == "COLUMN" and b == h == 1300 and legs == float(row["legs_z"])
            largest = max((a * 4 / math.pi) ** 0.5 for y, z, a in fibres)
            # Match the project column depth rule. No axial enhancement.
            faces = [(h - 56 - largest / 2, sum(a for y, z, a in fibres) / 2)]

        def capacity(d, area):
            tc = rc.table_19(100 * area / (b * d), fc)
            return min(4.0, tc + rc.STEEL_FACTOR * rc.STIRRUP_FY_LIMIT * rate / b) * b * d / 1000

        cap = min(capacity(*face) for face in faces)
        for index in group["indices"]:
            tag = rd.FRAME_TAG + index
            assert tag not in dims
            dims[tag] = (group["kind"], str(group["member"]), b, h, fc, group["zone"])
            limits[tag] = cap
    assert Counter(t[0] for t in dims.values()) == {"BEAM": 3300, "COLUMN": 450}
    return dims, limits


def screens(folder, data, job, model, header_map):
    # Preserve the Study45 numerical/side distinction and recorder selection.
    name = job["id"]
    plan = job["plan"]
    axis = plan["orientation"]
    d = read(folder / "Reinforcement_Design.json")
    assert d["steel_fy_MPa"] == 550 and d["layout"] == "M5"
    assert d["model_sha256"] == job["model_sha256"] and d["mechanical_frame_sha256"] == job["frame_sha256"]
    assert d["plate_schedule_mm"] == job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    assert len(d["walls"]) == 225 and all(
        w["thickness_mm"] == 600
        and w["net_mm"] == 600 - w["plate_mm"]
        and w["plate_mm"] == (55 if w["z_m"] < 20 else 36)
        for w in d["walls"]
    )
    dims, limits = sections(d)
    with patch.object(rt, "payload", return_value=read(model)):
        run = result_book.load_run(folder)
        angles = rd.wall_shear_angles(run, rd.wall_shells(run))
    common = dict(
        layout="M5",
        earthquake=plan["event"],
        direction=axis,
        part=plan["peak_part"],
        source=name,
        model_sha256=job["model_sha256"],
        run=folder.name,
        method="NLTHA",
        state="ULS",
    )
    values = {}

    def add(key, storey, obj, demand, limit, note="", when="", spec=None, clock="Member_History.f32"):
        s = spec or rd.CHECKS[key]
        x, cap = float(demand), float(limit)
        assert x >= 0 and cap > 0 and math.isfinite(x) and math.isfinite(cap)
        ratio = x / cap
        values.setdefault(key, []).append(
            dict(
                common,
                key=key,
                member=NAMES[s.member],
                check=s.title,
                role="Comparison" if s.side else "Screen",
                status=("REVIEW" if s.side else "OVER") if ratio > 1 else "WITHIN",
                ratio=ratio,
                demand=x,
                capacity=cap,
                unit=s.unit,
                storey=storey,
                object=obj,
                remark=note,
                time_s=when,
                time_source=clock if when != "" else "",
                basis=s.basis,
            )
        )

    for direction, vec in run["drift"].items():
        for i, v in enumerate(vec, 1):
            add("drift", i, direction, v, 0.025)
    frame = {}
    for r in run["states"]:
        tag = int(r["element"])
        kind = r["category"].lower()
        ident = f"{r['member']} / {tag}"
        level = r["storey"]
        if r["core_ratio"] and kind == "wall":
            add("wall_core", level, ident, r["core_ratio"], 1.0, "Confined boundary panels")
        if tag in dims:
            assert tag not in frame and (kind.upper(), str(r["member"])) == dims[tag][:2]
            frame[tag] = r
            add(
                kind + "_shear",
                level,
                ident,
                r["shear_kN"],
                limits[tag],
                "Envelope. Matched cage shear with weaker face, 4 MPa ceiling and no axial enhancement.",
            )
            if r["yield_ratio"]:
                add(
                    kind + "_yield",
                    level,
                    ident,
                    r["yield_ratio"],
                    1.0,
                    spec=rd.Check(
                        kind.capitalize() + "s",
                        "Bar yield reference",
                        "ratio",
                        "Peak strain divided by yield strain",
                        True,
                    ),
                )
    assert frame.keys() == dims.keys()
    # The frame's saved core_ratio is a bar compression proxy. Read confined
    # concrete directly, matching all ends, section limits and material states.
    from components.nonlinear_time_history.full_recorders import read_peaks

    model_sections = read(data / "Designed_Reinforcement_In_Model.json")
    layouts = {r["section_tag"]: r for r in model_sections["layouts"] if "section_tag" in r}
    states = {int(r["element"]): r for r in rows(data / "Material_States.csv")}
    core = {}
    for group in run["index"]["native"]:
        filename = group["file"]
        if not filename.startswith(("Beam_Peak_Core_", "Column_Peak_Core_")):
            continue
        record, bound = read_peaks(data, filename)
        assert record["channels"][1] == "core_strain"
        for tag, v in zip(record["tags"], bound[0, :, 1], strict=True):
            assert math.isfinite(v)
            core[tag] = max(core.get(tag, 0.0), -float(v))
    assert core.keys() == dims.keys()
    for tag, v in core.items():
        r = frame[tag]
        kind = r["category"].lower()
        section = layouts[model_sections["frame_section"][str(tag - run["index"]["frame_tag_base"])]]
        assert math.isclose(float(r["core_strain_limit"]), section["eps_cu"], rel_tol=1e-5)
        assert (v >= section["eps_cu"]) == (states[tag]["state"] == "CORE_CRUSHED")
        uid = f"{r['member']} / {tag}"
        add(
            kind + "_core",
            r["storey"],
            uid,
            v,
            section["eps_cu"],
            states[tag]["state"],
            spec=rd.Check(
                kind.capitalize() + "s",
                "Confined core strain",
                "strain",
                "Native concrete compression envelope divided by the matched section strain limit",
            ),
        )
        cover = states[tag]["cover_compression_strain"]
        if cover:
            add(
                kind + "_cover",
                r["storey"],
                uid,
                abs(float(cover)),
                abs(section["eps_cover_lost"]),
                states[tag]["state"],
                spec=rd.Check(
                    kind.capitalize() + "s",
                    "Cover loss reference",
                    "strain",
                    "Material-state envelope divided by the unconfined cover strain limit",
                    True,
                ),
            )
    for r in rt._frames(run, "COLUMN").rows:
        kind, member, b, h, fc, _ = dims[r["element"]]
        add(
            "column_axial",
            r["storey"],
            member,
            r["compression_kN"],
            0.40 * fc * b * h / 1000,
            "Biaxial interaction remains separate.",
        )
    names, ch, series = run["members"].group("BEAM")
    (tags,) = [g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM"]
    assert len(set(tags)) == len(tags) == 3300 and len(set(names)) == 750
    for i, (tag, member) in enumerate(zip(tags, names, strict=True)):
        kind, uid, b, h, fc, zone = dims[tag]
        assert kind == "BEAM" and uid == str(member)
        vy, vz, torque = (np.asarray(series[:, i, ch.index(k)], float) for k in ("VY", "VZ", "T"))
        shear = np.hypot(vy, vz)
        cap = rd.cracking_torque(b, h, fc)
        for raw in (False, True):
            equiv = shear + 1600 * (abs(torque) if raw else np.minimum(abs(torque), cap)) / b
            j = int(np.argmax(equiv))
            note = f"{zone} {b:g} × {h:g} mm. Simultaneous sampled V {shear[j]:.3f} kN, T {torque[j]:.3f} kNm. Cracking torque {cap:.3f} kNm."
            add(
                "beam_uncapped" if raw else "beam_shear_torsion",
                frame[tag]["storey"],
                f"{uid} / {tag}",
                equiv[j],
                limits[tag],
                note,
                plan["start_s"] + float(run["members"].time[j]),
                rd.Check(
                    "Beams",
                    "Uncapped torque sensitivity",
                    "kN",
                    "Full sampled torque in equivalent shear",
                    True,
                )
                if raw
                else None,
            )

    for storey, pier, angle in angles:
        add("wall_shear_angle", storey, pier, angle, rd.SHEAR_ANGLE, "Area-weighted element envelope")
    bars, struts = rd.wall_shear_strains(run)
    for key, rows0, limit in (
        ("wall_shear_bars", bars, rd.yield_strain(d)),
        ("wall_shear_struts", struts, rd.CRUSHING_STRAIN),
    ):
        for level, member, v in rows0:
            add(key, level, member, v, limit)
    walls = rt._walls(run)
    for entry in rd.aci_strains(walls.rows):
        add(*entry)
    coupling = rt._coupling(run).rows
    assert len(coupling) == len({r["beam"] for r in coupling}) == 100
    headers = {r["object"]: r for r in rows(header_map)}
    for r in coupling:
        ref = headers[str(r["beam"])]
        assert math.isclose(float(ref["hinge_nominal_kN"]), r["capacity_kN"], rel_tol=2e-5)
        add(
            "coupling_design_ref",
            r["storey"],
            r["beam"],
            r["shear_kN"],
            ref["design_strength_kN"],
            ref["opening"],
            spec=rd.Check(
                "Coupling beams",
                "Diagonal shear reference",
                "kN",
                "Hinge shear divided by matched diagonal design strength. Check hinge rotation independently.",
                True,
            ),
        )
        add(
            "coupling_shear",
            r["storey"],
            r["beam"],
            r["shear_kN"],
            r["capacity_kN"],
            "Hinge yield reference. Rotation governs strength loss.",
        )
        add("coupling_turn", r["storey"], r["beam"], r["rotation_mrad"], r["plateau_mrad"], r["state"])
    braces = rt._braces(run).rows
    assert len(braces) == len({b["brace"] for b in braces}) == 112
    legs = {str(b["source"]): b for b in read(data / rt.BRACES)["braces"]}
    envelopes = {b["member"]: b for b in rows(data / "Brace_Envelopes.csv")}
    for b in legs.values():
        assert b["chs_basis"] == "CHS_IS800_PIN_V1" and b["E_MPa"] == 200000
        assert math.isclose(b["effective_length_m"], 4.841487374764079, rel_tol=1e-6)
    for entry in rd.brace_deformations(run, braces):
        add(*entry)
    for r in braces:
        name0 = r["brace"]
        for side, cap, peak in [
            ("tension", "yield_kN", "N_max_time_s"),
            ("compression", "buckling_kN", "N_min_time_s"),
        ]:
            v = r[side + "_kN"]
            ref = legs[name0]["design_" + side + "_kN"]
            t = plan["start_s"] + float(envelopes[name0][peak]) if v > 0 else ""
            add(
                "brace_" + side,
                r["storey"],
                name0,
                v,
                r[cap],
                "Nominal model reference",
                t,
                clock="Brace_Envelopes.csv",
            )
            add(
                "brace_design_" + side,
                r["storey"],
                name0,
                v,
                ref,
                "CHS 406.4 × 20 mm, 200 GPa, pinned",
                t,
                rd.Check(
                    "Braces",
                    "Design " + side + " reference",
                    "kN",
                    "Recorded axial demand versus IS 800 design reference. Inelastic deformation is screened separately.",
                    True,
                ),
                clock="Brace_Envelopes.csv",
            )
    assert not read(folder / "Inputs.json")["devices"]
    expected = dict(
        drift=50,
        column_shear=450,
        column_core=450,
        column_axial=450,
        column_yield=450,
        beam_cover=3300,
        column_cover=450,
        beam_shear=3300,
        beam_shear_torsion=3300,
        beam_core=3300,
        beam_yield=3300,
        beam_uncapped=3300,
        coupling_shear=100,
        coupling_turn=100,
        coupling_design_ref=100,
        brace_shortening=112,
        brace_extension=112,
        brace_design_tension=112,
        brace_design_compression=112,
        brace_fracture=112,
        brace_tension=112,
        brace_compression=112,
        wall_shear_angle=225,
        wall_shear_bars=3200,
        wall_shear_struts=3200,
        wall_aci_concrete=3200,
        wall_aci_bars=3200,
    )

    expected["wall_core"] = 3200
    require({k: len(v) for k, v in values.items()} == expected, "Incomplete member screen inventory")
    require(len(headers) == 100 and len(legs) == 112, "Incomplete coupling/brace assignment")
    return values, run["members"], frame, d


def signed_check(root, folder, data, identity, end, clock, members, design, values):
    study = identity["job"]["study"]
    p = folder / "SignedCuts"
    capture = read(root / "Capture.json")
    receipt = read(p / "Receipt.json", capture["receipt_sha256"])
    signed = end["signed" if study == BASE else "cuts"]
    require(capture["binding"] == receipt["identity"] == identity["binding"], "Wrong cut binding")
    require(
        receipt["schema"] == study + "-pier-v1"
        and signed["peak_matches"] == 375
        and len(clock) == capture["states"] == receipt["states"] == signed["states"]
        and signed["data_sha256"] == receipt["data_sha256"],
        "Incomplete signed receipt",
    )
    require(receipt["channels"] == list(cuts.step_cuts._FIELDS), "Wrong channel order")
    raw = p / "Actions.f64"
    sha(raw, signed["data_sha256"])
    require(raw.stat().st_size == len(clock) * 72008, "Truncated signed history")
    series = np.memmap(raw, mode="r", dtype="<f8", shape=(len(clock), 9001))
    require(np.array_equal(series[:, 0], clock), "Signed time mismatch")
    stream = series[:, 1:].reshape(-1, 375, 4, 6)
    sections = read(data / "Wall_Pier_Section_Forces.json")
    require(
        sections["samples"] == len(clock)
        and sections["through_s"] == clock[-1]
        and receipt["cuts"] == cuts.step_cuts._keys(sections["cuts"]),
        "Pier order or coverage",
    )
    labels, fields, sampled = members.group("PIER")
    positions = np.searchsorted(clock.astype("<f4"), members.time)
    require(
        len(positions) > 1
        and positions[0] == 0
        and np.all(np.diff(positions) > 0)
        and np.array_equal(clock[positions].astype("<f4"), members.time),
        "Invalid sampled clock",
    )
    require(
        list(labels) == [f"{k}@{z:g}" for k, z in receipt["cuts"]]
        and list(fields) == receipt["channels"][:12],
        "Sampled cut order",
    )
    for i in range(0, len(positions), 16):
        block = stream[positions[i : i + 16], :, :2].reshape(-1, 375, 12).astype("<f4")
        require(np.array_equal(sampled[i : i + 16], block), "Sampled cut mismatch")
    checks = rows(data / "Wall_Shear_ACI_Checks.csv")
    piers = {r["member"]: r for r in checks if r["scope"] == "PIER"}
    storeys = {(int(r["storey"]), r["member"].split()[1]): r for r in checks if r["scope"] == "STOREY"}
    walls = {w["pier"]: w for w in design["walls"]}
    require(
        len(checks) == 275
        and len(piers) == 225
        and set(piers) == set(walls)
        and all(r["decides"] == "plate" for r in checks),
        "Wall inventory",
    )
    start = identity["job"]["plan"]["start_s"]

    def add(key, role, row, ratio, record, where):
        require(math.isfinite(ratio) and ratio >= 0, "Invalid " + key)
        group = "Steel plate" if key.startswith("plate_") else "Shear wall"
        values.setdefault(key, []).append(
            dict(
                role=role,
                ratio=ratio,
                member=group,
                storey=row["storey"],
                object=where,
                time_s=record,
                unit="ratio",
            )
        )

    peaks = {}
    error = np.zeros(6)
    governance = None
    for i, cut in enumerate(sections["cuts"]):
        tag = cut["pier"]
        level = int(piers[tag]["storey"])
        r, points, balance = cuts.member(cut, walls[tag], level, clock, start, stream[:, i].copy())
        error = np.maximum(error, balance)
        if governance is None or r["pier_screen"] > governance["pier_screen"]:
            governance = {
                k: r[k]
                for k in (
                    "cut",
                    "storey",
                    "plate_mm",
                    "pier_screen",
                    "total_record_s",
                    "total_V_kN",
                    "plate_V_kN",
                    "rc_V_kN",
                    "link_V_kN",
                    "plate_fraction",
                    "rc_fraction",
                    "link_fraction",
                )
            }
        peaks[tag] = max(peaks.get(tag, 0), r["pier_screen"])
        for key, role, ratio, record in (
            ("pier", "Screen", "pier_screen", "total_record_s"),
            ("plate_shear", "Screen", "plate_screen", "plate_record_s"),
            ("plate_NMV", "Comparison", "NMV_reference", "NMV_record_s"),
            ("net_RC_stress", "Comparison", "RC_stress_reference", "rc_record_s"),
        ):
            add(key, role, r, r[ratio], r[record], r["cut"])
    require(set(peaks) == set(walls), "Missing pier")
    for key, ratio in peaks.items():
        cuts.check(ratio, piers[key]["use"])
    for r in cuts.floor_rows(data, storeys, piers, walls, clock, start):
        add("wall_storey", "Screen", r, r["storey_screen"], r["record_s"], r["axis"])
    return (
        dict(
            sha256=signed["data_sha256"],
            cuts=375,
            whole_pier=governance,
            max_abs_balance=dict(zip(cuts.DIM, error, strict=True)),
        ),
        positions,
        stream,
        labels,
    )


def paired_braces(model):
    groups = defaultdict(list)
    beams = defaultdict(list)
    nodes = model["nodes"]
    for i, f in enumerate(model["frames"]):
        if f["category"] == "BEAM":
            for n in f["nodes"]:
                beams[n].append((f["object"], rd.FRAME_TAG + i))
        if f["category"] != "BRACE":
            continue
        base, apex = sorted(f["nodes"], key=lambda n: nodes[str(n)][2])
        vector = np.subtract(nodes[str(apex)], nodes[str(base)])
        length = float(np.linalg.norm(vector))
        require(math.isclose(length, f["length"]) and vector[2] > 0, "Brace orientation or length")
        groups[apex].append((str(f["object"]), vector[2] / length))
    pairs = {}
    for node, legs in groups.items():
        sides = beams[node]
        require(len(legs) == 2 and len(sides) == 2 and sides[0][0] == sides[1][0], "Unmatched brace apex")
        key = str(sides[0][0])
        require(key not in pairs, "Receiver repeated")
        level = {51.8: 13, 99.6: 25}[round(nodes[str(node)][2], 6)]
        pairs[key] = (level, sorted(legs), sorted(t for _, t in sides))
    require(Counter(r[0] for r in pairs.values()) == {13: 28, 25: 28}, "Expected 56 receiver beams")
    return pairs


def actions(data, model, clock, members, positions, frame, start):
    # Axial projection along the undeformed chord only. An in-plane imbalance proxy.
    names, x = audit.matrix(data / "Brace_History.csv")
    audit.eq(x[:, 0], clock, rtol=1e-8)
    legs = {s[1:-5]: x[:, i] for i, s in enumerate(names) if s.endswith("_N_kN")}
    pairs = paired_braces(model)
    require(set(legs) == {leg for _, group, _ in pairs.values() for leg, _ in group}, "Brace identities")
    cols, axial = audit.matrix(data / "Column_Axial_History.csv")
    audit.eq(axial[:, 0], clock, rtol=1e-8)
    require(len(cols) == 451, "Column history")
    coupling, history = audit.matrix(data / "Coupling_Beam_History.csv")
    audit.eq(history[:, 0], clock, rtol=1e-8)
    require(len(coupling) == 201, "Coupling history")
    beam_ids, bch, bvalues = members.group("BEAM")
    (tags,) = [g["tags"] for g in members.index["groups"] if g["category"] == "BEAM"]
    ix = {tag: i for i, tag in enumerate(tags)}
    output = {}
    for beam, (floor, group, sides) in pairs.items():
        require(
            all(str(beam_ids[ix[tag]]) == beam and int(frame[tag]["storey"]) == floor for tag in sides),
            "Receiver identity",
        )
        chord = sum(legs[leg] * cos for leg, cos in group)
        j = int(np.argmax(np.abs(chord)))
        sample = int(np.argmax(np.abs(chord[positions])))
        k = positions[sample]
        sides_at_sample = {
            str(tag): {
                name: float(bvalues[sample, ix[tag], bch.index(name)])
                for name in ("N", "VY", "VZ", "T", "MY_I", "MZ_I", "MY_J", "MZ_J")
            }
            for tag in sides
        }
        output[beam] = dict(
            storey=floor,
            abs_projection_kN=abs(chord[j]),
            record_s=start + clock[j],
            signed_down_kN=chord[j],
            legs_kN={leg: legs[leg][j] for leg, _ in group},
            sampled_record_s=start + clock[k],
            sampled_down_kN=chord[k],
            sampled_legs_kN={leg: legs[leg][k] for leg, _ in group},
            sampled_segments=sides_at_sample,
        )
    material = rows(data / "Material_States.csv")
    yield_rows = {}
    for r in material:
        cat = r["category"]
        if cat not in ("BEAM", "COLUMN") or not r["STEEL_YIELDED_s"]:
            continue
        t = float(r["STEEL_YIELDED_s"])
        require(math.isfinite(t) and 0 <= t <= clock[-1] + 1e-7, "Bad yield time")
        yield_rows.setdefault(cat, []).append((t, r["member"], r["element"]))
    first = {}
    for cat in ("BEAM", "COLUMN"):
        sequence = sorted(yield_rows.get(cat, []))
        first[cat] = dict(
            elements=len(sequence),
            first_s=start + sequence[0][0] if sequence else None,
            first=[dict(member=m, element=e) for t, m, e in sequence if t == sequence[0][0]],
        )
    return output, first


def aggregate(values):
    result = {}
    for key, rows0 in values.items():
        require(
            rows0 and len({(r["storey"], str(r["object"])) for r in rows0}) == len(rows0),
            "Duplicated result " + key,
        )
        peak = max(rows0, key=lambda r: r["ratio"])
        above = [r for r in rows0 if r["ratio"] > 1]
        role = peak["role"]
        result[key] = dict(
            member=peak["member"],
            role=role,
            entries=len(rows0),
            above=len(above),
            distinct_above=len({(r["storey"], str(r["object"]).split(" / ")[0]) for r in above}),
            ratio=peak["ratio"],
            status=("OVER" if role == "Screen" else "REVIEW") if above else "WITHIN",
            storey=peak["storey"],
            object=peak["object"],
            record_s=peak["time_s"] if peak["time_s"] != "" else None,
            demand=peak.get("demand"),
            capacity=peak.get("capacity"),
            unit=peak["unit"],
        )
    return result


def sensors(d):
    tags = set()
    names = set()
    for f in d["frame_map"]:
        if f["kind"] != "BEAM":
            continue
        row = d["sections"][f["matched_id"]]
        bars = json.loads(row["fibres_y_z_mm_area_mm2"])
        h = float(row["depth_mm"])
        requests = [
            min(bars, key=lambda bar: (10_000 * sy - bar[0]) ** 2 + (10_000 * sz - bar[1]) ** 2)
            for sy in (-1, 1)
            for sz in (-1, 1)
        ]
        if any(abs(z) < h / 3 for y, z, _ in requests):
            names.add(str(f["member"]))
            tags.update(100001 + i for i in f["indices"])
    return dict(elements=sorted(tags), beams=sorted(names))


def changes(roots):
    a, b = [read(root / RUN / "Reinforcement_Design.json") for root in roots.values()]

    def mapkey(row):
        return row["kind"], row["member"], row["zone"], tuple(row["indices"])

    frame_a, frame_b = [{mapkey(r): r["matched_id"] for r in d["frame_map"]} for d in (a, b)]
    require(frame_a.keys() == frame_b.keys() and len(frame_a) == 2228, "Frame mapping mismatch")
    changed = {key for key in frame_a if frame_a[key] != frame_b[key]}
    beams = {key[1] for key in changed if key[0] == "BEAM"}
    require(
        len(changed) == 168 and len(beams) == 56 and all(k[0] == "BEAM" for k in changed),
        "Unexpected frame difference",
    )
    walls_a, walls_b = [{w["pier"]: w for w in d["walls"]} for d in (a, b)]
    require(walls_a.keys() == walls_b.keys() and len(walls_a) == 225, "Pier mapping mismatch")
    wall_diff = [k for k in walls_a if walls_a[k] != walls_b[k]]
    require(len(wall_diff) == 110 and a["coupling_beams"] == b["coupling_beams"], "Unexpected cage change")
    return dict(
        changed_beams=sorted(beams),
        changed_zones=len(changed),
        changed_pier_cages=wall_diff,
        changed_column_cages=0,
        changed_coupling_cages=0,
        predicted_side_bar_requests={BASE: sensors(a), FIRST: sensors(b)},
    )


def run_result(output, root, study, identity):
    _, digest, location, header_digest = STUDIES[study]
    header = output / location / "HeaderMap.csv"
    sha(header, header_digest)
    end = read(root / "Finished.json")
    require(end["identity_sha256"] == digest, "Completion identity")
    folder = root / RUN
    data = folder / "NONLINEAR_RC/XY"
    job = identity["job"]
    summary = finish_check(end, identity, folder, data)
    clock = inventory(data)
    model = data.parent / "isolated_model" / rt.MODEL
    values, members, frame, design = screens(folder, data, job, model, header)
    detail_count = sum(map(len, values.values()))
    signed, positions, stream, labels = signed_check(
        root, folder, data, identity, end, clock, members, design, values
    )
    model_data = read(model)
    start = job["plan"]["start_s"]
    pairs, first = actions(data, model_data, clock, members, positions, frame, start)
    check = aggregate(values)
    d = summary["diagnostics"]
    quantities = [
        "max_floor_edge_drift_X",
        "max_floor_edge_drift_Y",
        "peak_roof_UX_m",
        "peak_roof_UY_m",
        "peak_base_shear_X_kN",
        "peak_base_shear_Y_kN",
        "peak_roof_torsion_rad",
    ]
    result = dict(
        job=job["id"],
        identity_sha256=digest,
        finished_sha256=sha(root / "Finished.json"),
        completed_sha256=end["completed_sha256"],
        member_sha256=end["member_sha256"],
        header_map_sha256=header_digest,
        model_sha256=job["model_sha256"],
        signed=signed,
        states=len(clock),
        samples=len(positions),
        steps=d["accepted_steps"],
        bisections=d.get("bisections", 0),
        relaxed_steps=0,
        member_detail_count=detail_count,
        numerical_screens=sum(r["role"] == "Screen" for r in check.values()),
        over_screen=[k for k, r in check.items() if r["status"] == "OVER"],
        above_reference=[k for k, r in check.items() if r["status"] == "REVIEW"],
        material_yield=first,
        fvd="N/A in M5",
        brace_pairs=pairs,
        total_downward_load_kN=model_data["total_downward_load_kN"],
        building={k: summary[k] for k in quantities},
    )
    return result, check, (clock, stream, list(labels))


def aligned(a, b):
    # Independent bisections may recover different substeps. Do not interpolate.
    x, y = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    for t in (x, y):
        require(len(t) > 1 and np.isfinite(t).all() and np.all(np.diff(t) > 2e-9), "Ambiguous state times")
    require(abs(x[0] - y[0]) < 1e-9 and abs(x[-1] - y[-1]) < 1e-9, "Incompatible time ranges")
    i, j = np.searchsorted(y, x - 1e-9), np.arange(len(x))
    j = j[i < len(y)]
    j = j[np.abs(y[i[j]] - x[j]) <= 1e-9]
    return j, i[j]


def simultaneous(history, first, second, start):
    a, x, na = history[BASE]
    b, y, nb = history[FIRST]
    require(na == nb and len(set(na)) == 375, "Unmatched cuts")
    ia, ib = aligned(a, b)

    def point(stream, i, k):
        return dict(zip(("total_kN", "plate_kN", "net_RC_kN", "link_kN"), stream[i, k, :, 0], strict=True))

    checks = []
    for study, case in ((BASE, first), (FIRST, second)):
        peak = case["signed"]["whole_pier"]
        k = na.index(peak["cut"])
        same = np.flatnonzero(abs(a[ia] + start - peak["total_record_s"]) <= 1e-9)
        row = dict(governs=study, cut=na[k], record_s=peak["total_record_s"], shared=bool(len(same)))
        if len(same):
            j = int(same[0])
            row[BASE] = point(x, ia[j], k)
            row[FIRST] = point(y, ib[j], k)
        checks.append(row)
    # Compare at the same cut, time and sign without subtracting unrelated peaks.
    best = None
    for begin in range(0, len(ia), 32):
        i, j = ia[begin : begin + 32], ib[begin : begin + 32]
        difference = y[j, :, 0, 0] - x[i, :, 0, 0]
        m, k = np.unravel_index(np.abs(difference).argmax(), difference.shape)
        if best is None or abs(difference[m, k]) > abs(best["delta_kN"]):
            best = dict(
                record_s=a[i[m]] + start,
                cut=na[k],
                delta_kN=difference[m, k],
                L5R40=point(x, i[m], k),
                OutriggerBeamsT1=point(y, j[m], k),
            )
    return dict(
        common_states=len(ia),
        exclusive_L5R40=len(a) - len(ia),
        exclusive_T1=len(b) - len(ib),
        at_governing_piers=checks,
        largest_signed_total_shear_change=best,
    )


def compare(output):
    roots = {s: output / v[0] / "Runs" / (s + "_" + RUN) for s, v in STUDIES.items()}
    waiting = pending(roots)
    cards = {s: input_card(root, s, STUDIES[s][1]) for s, root in roots.items()}
    paired(tuple(cards.values()))
    inputs = {
        s: dict(identity_sha256=STUDIES[s][1], **identity["binding"]) for s, (identity, _) in cards.items()
    }
    result = dict(
        status="PENDING",
        jobs=[root.name for root in roots.values()],
        pending=waiting,
        scope=SCOPE,
        inputs=inputs,
        changes=changes(roots),
    )
    if waiting:
        return result
    prepare(output)
    runs, groups, history = {}, {}, {}
    for s, root in roots.items():
        runs[s], groups[s], history[s] = run_result(output, root, s, cards[s][0])
    a, b = runs[BASE], runs[FIRST]
    require(
        a["brace_pairs"].keys() == b["brace_pairs"].keys() == set(result["changes"]["changed_beams"]),
        "Receiver identity mismatch",
    )
    for tag, left in a["brace_pairs"].items():
        right = b["brace_pairs"][tag]
        require(
            left["legs_kN"].keys() == right["legs_kN"].keys()
            and left["sampled_segments"].keys() == right["sampled_segments"].keys(),
            "Receiver pairing",
        )
    require(groups[BASE].keys() == groups[FIRST].keys(), "Unmatched member groups")
    checks = []
    for key, x in groups[BASE].items():
        y = groups[FIRST][key]
        require(all(x[k] == y[k] for k in ("role", "member", "entries", "unit")), "Mismatched check " + key)
        checks.append(dict(key=key, L5R40=x, OutriggerBeamsT1=y, delta_ratio=y["ratio"] - x["ratio"]))
    gaps = [
        "Only the identified short window. No full record or structural acceptance.",
        "Each check compares its own envelope. The governing locations and times may differ.",
        "Sampled frame combinations do not cover every accepted substep. No complete column PMM check.",
        "Brace projection uses nominal chord geometry. Local brace bending and apex equilibrium are separate.",
        "Material first-yield timing is a proxy. The native nearest-bar queries can pick side bars. See predicted_side_bar_requests.",
        "Coupling yield and plate interaction are references. Perfect bond is a modeling assumption.",
        "FVD absent from M5. Native ETABS equivalence, experimental validation and code acceptance unverified.",
    ]
    sync = simultaneous(history, a, b, inputs[BASE]["start_s"])
    result.update(status="DIAGNOSTIC_COMPARED", runs=runs, checks=checks, synchronous=sync, gaps=gaps)
    return result


def scalar(value):
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(type(value).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    args = parser.parse_args()
    try:
        answer = compare(args.outputs.resolve(strict=True))
        text = json.dumps(answer, default=scalar, allow_nan=False, indent=2)
    except (
        AssertionError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        RuntimeError,
        ImportError,
    ) as exc:
        import traceback

        frame = traceback.extract_tb(exc.__traceback__)[-1]
        print(
            json.dumps(
                dict(
                    status="BLOCKED",
                    error=type(exc).__name__,
                    reason=str(exc)[:220],
                    stage=frame.name,
                    line=frame.lineno,
                )
            ),
            file=sys.stderr,
        )
        return 1
    print(text)
    return 2 if answer["pending"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
