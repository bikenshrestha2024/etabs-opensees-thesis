"""Isolated Study 40 mechanical assignment adapter, one model per fresh process.

This module never launches a solver. Supply the reviewed source studies under
the original outputs root. Runtime hooks are local to the calling process.
"""
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
import csv
import hashlib
import importlib.util
import json
import math
import os
import sys
import threading

if not __debug__:
    raise RuntimeError("The original source adapters require Python assertions")

LOCK = threading.Lock()
HERE = Path(__file__).resolve().parent
TABLE_HASH = "bac9b342893760bc5a4d0e2d02a362dbd5223b17b425cf1f47908bb83949e75d"
FRAME_HASH = "008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f"
STUDIES = {"L5R40": ("Study40/Lower5", 5), "C36R40": ("Study40/Control", 0), "U55R39": ("Study39/U55", 25)}
DATA = "OpenSees_Complete_Model_Data_V118.json"
CFG = "OpenSees_Complete_Model_Config_V118.json"
SCOPE = "Mechanical input for isolated thesis analysis. Resistance and matched response require separate checks."

PINS_HASH = "cb9032b823871ea8c68aa041edb4ee93f5352ff25ed05ca33491b35897965312"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(f):
    return json.loads(f.read_bytes())


def sha(f):
    with f.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def save(f, info):
    with f.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(info, out, sort_keys=True, allow_nan=False, separators=(",", ":"))
        out.write("\n")


def load_source(name, path, digest):
    require(sha(path) == digest, "Source changed " + path.name)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _arm(outputs, study, layout):
    base, stories = STUDIES[study]
    root = Path(outputs).resolve() / base
    engine = root / "Engine"
    if study == "L5R40" and layout != "M5":
        root = Path(outputs).resolve() / "Study42/L5" / layout
    raw = (HERE / "Pins.json").read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == PINS_HASH, "Review pins changed")
    group = json.loads(raw)[study]
    require(layout in group["cases"], "No independent revised export for this layout")
    pin = group["cases"][layout]
    case = root / "Cases" / layout
    build = read(root / "Build" / f"Built{layout}.json")
    require(build["layout"] == layout and build["model_sha256"] == pin["model"] == sha(case / DATA)
            and build["config_sha256"] == pin["config"] == sha(case / CFG), "Stale model or configuration")
    cfg = read(case / CFG)
    stack = [55] * stories + [36] * (25 - stories)
    require(cfg["member_scope"]["study"] == study and cfg["member_scope"]["layout"] == layout
            and cfg["outrigger_layout"]["variant"] == layout and cfg["core_trial"]["plate_schedule_mm"] == stack,
            "Unexpected layout or stack")
    for rel, digest in group["engine"].items():
        require(sha(engine / "components" / rel) == digest, "Engine changed " + rel)
    for key, mod in list(sys.modules.items()):
        if key == "components" or key.startswith("components."):
            origin = getattr(mod, "__file__", None)
            require(origin and Path(origin).resolve().is_relative_to(engine), "Use one isolated engine per process")
    sys.path.insert(0, str(engine))
    from components.nonlinear_time_history import designed_reinforcement as dr, wall_boundary_mapping as wm
    from components.nonlinear_time_history import wall_steel_plates as wp
    from components.nbc105 import reinforcement_design as rd
    from components.model import lintel_beam_hinge as lh, wall_effective_stiffness as wes
    frames = Path(outputs).resolve() / "Study40/Frames"
    tables = frames / "Tables"
    require(sha(tables / "Digest.json") == TABLE_HASH, "Reinforcement source changed")
    for n, v in read(tables / "Digest.json").items():
        require(sha(tables / n) == v, "Mechanical input changed " + n)
    f = load_source("frame40", frames / "frame40.py", "226014eb8effe51395987a58de922bf28a2f851a7bfda22621d5c9fe2cb31fd7")
    payload = read(case / DATA)
    sections = f.read_sections(tables, payload)
    require(f.digest({k: f.signature(v) for k, v in sections.items()}) == FRAME_HASH,
            "Explicit fibre assignments do not match the reviewed frame")
    require(Counter(x[0] for x in sections.values()) == {"BEAM": 3300, "COLUMN": 450}, "Frame inventory")
    torsion = wes.torsion_trial(cfg, payload)
    require(len(torsion) == 42 and all(0 < x <= 1 for x in torsion.values()), "Missing compatibility beam torsion")
    wp.validate_schedule(cfg, {int(k): v for k, v in payload["nodes"].items()}, payload["shells"])
    require(wp.E == 200e6 and wp.FY == 345, "Unexpected plate materials")
    schedule = read(tables / "WallAndHeader.json")
    walls = {w["pier"]: w for w in schedule["walls"]}
    topo = wm.node_derived_pier_layout(payload, pin["model"])
    thickness = {}
    for p in topo["piers"]:
        indices = p["source_shell_indices"]
        w = walls[p["id"]]
        vals = {payload["shells"][i]["properties"]["steel_plate_m"] for i in indices}
        require(len(vals) == 1, "Inconsistent plate within pier")
        t = vals.pop() * 1000
        require(w["thickness_mm"] == 600 and t == (55 if w["z_m"] < 4 * stories else 36), "Pier geometry")
        for i in indices:
            props = payload["shells"][i]["properties"]
            require(i not in thickness and props["thickness"] == .6, "Duplicate or malformed panel")
            thickness[i] = t / 1000
        end = w["end_zone_mm"] if w["end_bars"] else 0
        area = 600 * ((w["length_mm"] - 2 * end) * w["web_ratio"] + 2 * end * (w["end_ratio"] or 0))
        w.update(plate_mm=t, net_mm=600-t, vertical_steel_mm2=area)
    require(len(walls) == len(topo["piers"]) == 225 and len(thickness) == 3200, "Missing plated piers")
    require(set(thickness) == {i for i, s in enumerate(payload["shells"]) if s["properties"].get("steel_plate_m")},
            "Plate outside pier")
    boundary = wm.designed_boundary_manifest(payload, pin["model"], schedule["walls"])
    require(len(boundary["panels"]) == 1150, "Unexpected boundaries")
    diagonal = {}
    headers = {h["beam"]: h for h in schedule["coupling_beams"]}
    for op in topo["openings"]:
        ids = op["header_shell_indices"]
        keys = {str(payload["shells"][i]["object"]) for i in ids if i not in thickness}
        require(len(keys) == 1 and set(ids).isdisjoint(thickness), "Missing or plated header")
        item = headers[op["id"]]
        count, dia = item["diagonal_bars"]
        area = count * math.pi * dia**2 / 4
        vn = 2 * .55 * area * math.sin(math.radians(item["diagonal_angle_deg"]))
        require(math.isclose(area, item["diagonal_provided_mm2"]) and math.isclose(.87 * vn, item["design_strength_kN"]),
                "Diagonal strength inconsistent with assigned bars")
        diagonal[keys.pop()] = item
    require(len(headers) == len(diagonal) == 100 and set(diagonal) == set(lh.lintel_objects()), "Header identities")
    schedule.update(study=study, layout=layout, model_sha256=pin["model"], config_sha256=pin["config"],
                    plate_schedule_mm=stack, mechanical_frame_sha256=FRAME_HASH, table_digest_sha256=TABLE_HASH,
                    approved=False, summary={}, scope=SCOPE, frame_capacity_status="NOT_IN_THIS_ASSIGNMENT",
                    sections={row["id"]: row for row in f.rows(tables / "Sections.csv")},
                    frame_map=[{k: item[k] for k in ("kind", "member", "zone", "matched_id")} |
                               {"indices": json.loads(item["indices"])} for item in f.rows(tables / "Map.csv")])
    expected = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / (
        "ULS_TBI_" + pin["model"][:12] + "_" + pin["config"][:12] + ".json")
    return SimpleNamespace(engine=engine, root=root, case=case, pin=pin, cfg=cfg, payload=payload, sections=sections, torsion=torsion,
                           boundary=boundary, diagonal=diagonal, schedule=schedule, thickness=thickness,
                           dr=dr, rd=rd, lh=lh, wm=wm, wp=wp, f=f, header=expected)


def verify_header(arm):
    require(arm.pin["header"] and arm.header.is_file() and sha(arm.header) == arm.pin["header"],
            "A current model-specific CQC receipt is required for the hinge assignment")
    raw = read(arm.header)
    require(raw["support_case"] == "PHYSICAL_32" and raw["seismic_mass_policy"] == "SOURCE_DISTRIBUTED"
            and raw["nmodes"] == raw["modal_static_solves"] == len(raw["periods_s"]) == 96
            and all(raw["effective_modal_mass_ratio"][k] >= .9 for k in "XY")
            and raw["geometry"] == dict(depth_m=1.5, tw_m=.6, ln_m=2., fck_mpa=45.)
            and raw["spectrum_config"] == dict(limit_state="ULS", soil="C", Z=.35, I=1., rmu=3.5,
                                                omegau=1.4, omegas=1.2, damping=.05),
            "Incorrect hinge demand case")
    arm.lh.validate_modal_demand(raw, model_dir=arm.case, basis="TBI", limit_state="ULS",
                                support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED")
    return raw

@contextmanager
def bindings(arm, source):
    """Bind one exact model in a dedicated isolated interpreter. Never launch analyses."""
    require(LOCK.acquire(blocking=False), "Nested or concurrent worker context")
    with ExitStack() as clean:
        clean.callback(LOCK.release)
        dr, rd, wm, lh = arm.dr, arm.rd, arm.wm, arm.lh
        from components.nonlinear_time_history import damped_outrigger as runner
        require(Path(runner.__file__).resolve().is_relative_to(arm.engine), "Foreign runner")
        for key in ("OPENSEES_LINTEL_ALPHA_DEG", "OPENSEES_LINTEL_FY_MPA"):
            if key in os.environ:
                clean.callback(os.environ.__setitem__, key, os.environ[key])
            else:
                clean.callback(os.environ.pop, key, None)
        os.environ["OPENSEES_LINTEL_FY_MPA"] = "550"
        native = lh.lintel_beam_hinge_plan
        schedule_sha = sha(source)
        require(read(source) == arm.schedule, "Modified reinforcement input")
        raw = verify_header(arm)
        expected_strength = dr.coupling_beam_demand(arm.schedule, arm.payload, raw)

        def exact(model, payload, torsion=None):
            require(model.design == arm.schedule and model.fy == 550 and model.confine_all_ends,
                    "Wrong material or schedule loaded")
            require(model.bar_law() == arm.schedule["witness_rebar_law"], "Changed frame material")
            require(torsion == arm.torsion, "Unexpected beam torsion multipliers")
            model.frame_cores = dr._frame_cores()
            require(model.frame_cores == {"BEAM": True, "COLUMN": True}, "Unconfined frame")
            require(payload["frames"] == arm.payload["frames"], "Changed frame indexing")
            result = {}
            for i, sec in arm.sections.items():
                factor = torsion.get(str(payload["frames"][i]["object"]), 1.) if sec[0] == "BEAM" else 1.
                result[i] = model.section(*sec, torsion_factor=factor, confined=True)
            require(len(result) == 3750 and min(result.values()) == dr.FRAME_TAG_BASE, "Frame coverage")
            return result

        def hinges(data, basis, with_demand=True, **kw):
            if not with_demand:
                return native(data, basis, with_demand=False, **kw)
            path = kw.get("demand_path") or os.environ.get("OPENSEES_LINTEL_DEMAND_JSON")
            require(basis == "TBI" and path and read(Path(path)) == expected_strength,
                    "Expected the complete bar-strength transformation of the pinned elastic demand")
            result = {}
            prior = os.environ.get("OPENSEES_LINTEL_ALPHA_DEG")
            try:
                for angle in sorted({v["diagonal_angle_deg"] for v in arm.diagonal.values()}):
                    os.environ["OPENSEES_LINTEL_ALPHA_DEG"] = str(angle)
                    group = native(data, basis, with_demand=True, **kw)
                    require(group.keys() == arm.diagonal.keys(), "Opening names changed")
                    for key, h in group.items():
                        row = arm.diagonal[key]
                        if row["diagonal_angle_deg"] != angle:
                            continue
                        require(h["alpha_deg"] == angle and h["fy_mpa"] == 550
                                and math.isclose(.87 * h["vn_kN"], row["design_strength_kN"])
                                and math.isclose(h["vu_kN"], row["design_strength_kN"]),
                                "Installed hinge strength differs from diagonal group")
                        result[key] = h
            finally:
                if prior is None:
                    os.environ.pop("OPENSEES_LINTEL_ALPHA_DEG", None)
                else:
                    os.environ["OPENSEES_LINTEL_ALPHA_DEG"] = prior
            require(len(result) == len(group) == 100, "Incomplete set of hinges")
            return {k: result[k] for k in group}

        def demand(case, limit_state, site=None):
            require(Path(case.root).resolve() == arm.case and limit_state == "ULS"
                    and case.model_sha256 == arm.pin["model"] and case.config_sha256 == arm.pin["config"]
                    and all(raw["spectrum_config"].get(k) == v for k, v in (site or {}).items()),
                    "Foreign demand case")
            verify_header(arm)
            return arm.header

        def latest(root, model_sha256):
            require(Path(root).resolve() == arm.case and model_sha256 == arm.pin["model"]
                    and sha(arm.case / CFG) == arm.pin["config"] and sha(arm.case / DATA) == model_sha256
                    and sha(source) == schedule_sha, "Stale schedule")
            return source

        def boundary(payload, model_sha256):
            require(model_sha256 == arm.pin["model"], "Wrong boundary model")
            manifest = wm.designed_boundary_manifest(payload, model_sha256, arm.schedule["walls"])
            require(manifest == arm.boundary, "Boundary partition changed")
            return manifest

        for instance, key, value in (
            (dr.DesignedModel, "frames", exact), (lh, "lintel_beam_hinge_plan", hinges),
            (rd, "FY", 550.), (rd, "latest_design", latest),
            (runner, "coupling_demand", demand), (wm, "node_derived_manifest", boundary),
        ):
            clean.callback(setattr, instance, key, getattr(instance, key))
            setattr(instance, key, value)
        yield SimpleNamespace(arm=arm, source=source, schedule_sha256=schedule_sha, strength=expected_strength,
                              runner=runner)


@contextmanager
def runtime(study, layout, prepared_folder, *, outputs=None):
    """Consume a verified offline adapter pack in a dedicated worker process.

    No general design search, demand solve, grid registration or process creation.
    The outer worker remains responsible for motion, resource and analysis gates.
    """
    folder = Path(prepared_folder).resolve()
    receipt = read(folder / "Verified.json")
    require(receipt["study"] == study and receipt["layout"] == layout and receipt["verified_commands"] is True,
            "Missing assignment verification")
    for name in ("Reinforcement_Design.json", "Wall_Boundary_Zones.json", "Coupling_Beam_Strength.json",
                 "Designed_Reinforcement_In_Model.json", "HeaderMap.csv"):
        require(sha(folder / name) == receipt["sha256"][name], "Evidence changed " + name)
    arm = _arm(outputs or HERE.parents[1], study, layout)
    require(read(folder / "Wall_Boundary_Zones.json") == json.loads(json.dumps(arm.boundary, allow_nan=False)), "Partition discrepancy")
    with bindings(arm, folder / "Reinforcement_Design.json") as ctx:
        require(ctx.strength == read(folder / "Coupling_Beam_Strength.json"), "Unexpected hinge input")
        yield ctx
