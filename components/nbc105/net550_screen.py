"""Read-only checks of the Common550 DKGQ gross and corrected linear trials.

[REF docs/source/components/nbc105/net550_screen.py.md]
"""
from __future__ import annotations

from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

from components.nbc105 import rc_section_design as rc
from components.nbc105.reinforcement_design import beam_zones

NAMES = tuple(f"M{i}" for i in range(7))
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
LEDGER = "NBC105_ESM_Story_Weights_Assembled_V118.csv"
COMMON = dict(beams=1786, columns=450, walls=225, coupling_beams=100, slabs=350, joints=900)
BRACES = (0, 20, 0, 56, 36, 112, 72)
DEVICES = (0, 0, 20, 0, 20, 0, 40)


def _check(ok, what):
    if not ok:
        raise ValueError(str(what))


def _read(path):
    return json.loads(path.read_bytes())


def _hash(path):
    return sha256(path.read_bytes()).hexdigest()


def _results(folder, case, frames):
    """Recheck the saved publisher hashes, including both ends of each member."""
    manifest = folder.parent / "00_INPUT_SOURCE"
    published = _read(manifest / "GUI_ANALYSIS_OUTPUTS.json")
    hashes = {Path(r["path"].replace("\\", "/")).name: r["sha256"] for r in published}
    actions = "Native_Member_" + ("Component_Envelopes" if case.startswith("MRSM") else "Actions") + ".csv"
    rows = {actions: frames * 2, "Native_Wall_Section_Actions.csv": 950, case + ".csv": 33}
    if case == "ULS_GRAVITY":
        rows["Native_Member_Gravity_1.0D_0.5L.csv"] = frames * 2
    _check(set(hashes) == set(rows) | {"Linear_Combination_Source.json", case + ".json"}, folder)
    for name, expected in hashes.items():
        data = (folder / name).read_bytes()
        _check(sha256(data).hexdigest() == expected, folder / name)
        if name in rows:
            _check(data.rstrip().count(b"\n") == rows[name], folder / name)
    return _read(manifest / "CASE_MANIFEST.json")


GROSS_DESIGN = "20261226_223525"
NET = "BESIDE_PLATE"
RUNTIME = {
    "model/assembly.py": "assembly_sha256",
    "nonlinear_time_history/wall_steel_plates.py": "plate_code_sha256",
}
# Prior runs retain only the first two runtime hashes in WallCheck and the floor helper in Path.
DKGQ = "21d1bc0ee1eb8e6b2c9f32f89f610c68b113462a4240d54896acdd0c6b615bf4"


def _runtime(base, trial, corrected, model, config):
    path = trial / "WallCheck/WallCheck.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        row, = [r for r in csv.DictReader(f) if r["layout"] == base.name]
    status = "NET_ONCE" if corrected else "GROSS_PLUS_STEEL"
    _check(row["model_sha256"] == model and row["config_sha256"] == config
           and row["mass_status"] == "NET_ONCE"
           and all(row[s + "_section_status"] == status for s in ("ULS", "SLS")), path)
    hashes = {k: row[v] for k, v in RUNTIME.items()}
    if corrected:
        lib = base / "OpenSees_Runtime_V118/components"
        _check(all(_hash(lib / k) == digest for k, digest in hashes.items()), f"Runtime drift in {base}")
        for key in ("shared/shell_actions.py", "nonlinear_time_history/designed_reinforcement.py",
                    "nbc105/reinforcement_design.py"):
            hashes[key] = _hash(lib / key)
    else:
        identity = _read(trial / "Path" / base.name / "Identity.json")
        _check(identity[MODEL] == model and identity[CONFIG] == config
               and identity["assembly.py"] == row["assembly_sha256"], base)
        hashes["shared/shell_actions.py"] = identity["shell_actions.py"]
    _check(hashes["shared/shell_actions.py"] == DKGQ, "Unexpected floor code")
    return row, hashes


def _design_matches(data, corrected):
    walls = data["walls"]
    return len(walls) == 225 and all(
        r.get("fck_MPa") == 45 and r.get("thickness_mm") == 600 and r.get("plate_mm") == 36
        and (r.get("net_mm") == 564 if corrected else r.get("net_mm") is None) for r in walls)


def _design(diag, corrected):
    files = diag / "REINFORCEMENT_DESIGN"
    paths = sorted(files.glob("*/Reinforcement_Design.json")) if corrected else [
        files / GROSS_DESIGN / "Reinforcement_Design.json"]
    if not paths or not paths[-1].is_file() or corrected and paths[-1].parent.name <= GROSS_DESIGN:
        return None
    path = paths[-1]
    return path if _design_matches(_read(path), corrected) else None


def _cases(base, corrected):
    found = {}
    for stage in ("03_ESM", "05_MRSM"):
        for path in (base / stage).glob("RUNS/LINEAR_FOUNDATION_*/*/*/02_RESULTS/Linear_Combination_Source.json"):
            s = _read(path)
            if s.get("wall_concrete") != (NET if corrected else None):
                continue
            case = path.parents[2].name
            _check(case not in found, f"Duplicate case on chosen basis in {path}")
            found[case] = (path, s)
    return found


def _job(base, cases, model):
    # The case GUIDs link the numerical combinations to a job. A model hash alone
    # is insufficient because the two wall conventions have identical exports.
    refs = {p.parents[1].name for p, _ in cases.values()}
    root = base / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks"
    matches = []
    for path in root.glob("*/Status.json"):
        job = _read(path)
        if job["model_sha256"] != model or job["status"] not in {"FINISHED", "FINISHED WITH ERRORS"}:
            continue
        jobs = {j["key"]: j["status"] for j in job["jobs"]}
        if any(jobs.get(k) != "DONE" for k in ("GRAVITY", "COMBINATIONS_ULS", "COMBINATIONS_SLS",
                                               "RAYLEIGH_ULS", "RAYLEIGH_SLS")):
            continue
        published = {Path(line.replace("\\", "/")).name for log in path.parent.glob("COMBINATIONS_*.log")
                     for line in log.read_text(encoding="utf-8-sig").splitlines()
                     if line.startswith(("[ESM SAVED]", "[MRSM SAVED]"))}
        if refs == published and len(refs) == 49:
            matches.append((path.parent, jobs))
    _check(len(matches) == 1, f"Missing or ambiguous matching run in {base}")
    folder, jobs = matches[0]
    log = (folder / "GRAVITY.log").read_text(encoding="utf-8-sig")
    gravity, = [p for p in (base / "02_GRAVITY").rglob("Direct_OpenSees_Gravity_Summary.json")
                if p.parent.name in log]
    return folder.name, jobs, gravity


def _folder(outputs, corrected):
    trial = Path(outputs) / "Slab_Transfer_550"
    return trial / "Corrected" if corrected else trial


def readiness(outputs, *, corrected=True):
    """Inventory before a full audit. [REF docs/source/components/nbc105/net550_screen.py.md]"""
    result = {}
    for name in NAMES:
        base = Path(outputs) / "Common550_CHS406x20_P36" / name
        cases = _cases(base, corrected)
        design = _design(base / "09_SOFTWARE_DIAGNOSTICS", corrected)
        counts = Counter((s["method"], s["limit_state"]) for _, s in cases.values())
        result[name] = dict(cases=len(cases), by_state={f"{k}_{s}": v for (k, s), v in counts.items()},
                            design=design.parent.name if design else None)
    return result


def _sources(base, design, data, i, cases):
    model, cfg, weight = map(_hash, (base / MODEL, base / CONFIG, base / LEDGER))
    _check(model == data["model_sha256"], design)
    sources, found, modal = {}, set(), {}
    _check(Counter((s["method"], s["limit_state"]) for _, s in cases.values()) == {
        ("ESM", "ULS"): 17, ("MRSM", "ULS"): 16, ("ESM", "SLS"): 8, ("MRSM", "SLS"): 8
    }, f"Incomplete linear cases in {base}")
    for case, (path, s) in cases.items():
        _check(case not in found and case in data["combinations"], case)
        found.add(case)
        _check(s["model_sha256"] == model and s["config_sha256"] == cfg
               and s["story_weight_sha256"] == weight and len(set(s["physical_supports"])) == 32, path)
        if not sources:
            sources = {name: _hash(base / name) for name in s["source_sha256"]}
        _check(sources and sources == s["source_sha256"], path)
        _check(s["geometry"] == "First-order elastic" and s["coupling_beam_basis"] == "TBI"
               and s["stiffness_basis"] == "LEGACY_GROSS_SHELL" and not s["plate"]
               and len(s["damper_hosts_left_out"]) == DEVICES[i], path)
        manifest = _results(path.parent, case, 3750 + BRACES[i])
        _check(manifest["model_sha256"] == model and manifest["case_id"] == case
               and manifest["solver_status"] == "COMPLETED_SOLVER_ONLY", path)
        _check(path.stat().st_mtime <= design.stat().st_mtime, f"Newer actions in {path}")
        if s["method"] == "MRSM":
            info = s["modal"]
            result = dict(mass_percent=info["mass_percent"], modes=info["modes"],
                          esm_eligible=all(v["eligible"] for v in s["esm_axes"].values()),
                          scales={k: v["force_scale"] for k, v in info["cases"].items()})
            _check(modal.setdefault(s["limit_state"], result) == result, path)
    _check(len(found) == 49 and found == set(data["combinations"]) and set(modal) == {"ULS", "SLS"}, base)
    return dict(model_sha256=model, design_sha256=_hash(design), ledger_sha256=weight,
                combinations=len(found), modal=modal)


def _demand(row, arms, share, yield_vertical):
    # Fixed bars and gravity. Left and right clear distances from the saved beam convention.
    a, b = arms
    g = row["brace_pull_gravity_kNm"]
    old = row["brace_pull_kN"]
    span = a + b
    simple = g * 4 * row["span_m"] / span**2
    _check(math.isclose(row["V_brace_pull_kN"], old * max(arms) / span + simple), row["beam"])
    moment = lambda p: p * a * b / span + g
    resistance = moment(old) / row["brace_pull_use"]
    _check(math.isclose(moment(.7 * yield_vertical) / resistance, row["brace_pull_code_use"]), row["beam"])
    load = (1 - share) * yield_vertical
    return load * max(arms) / span + simple, moment(load) / resistance


def _saved_shear_factor(rows):
    """Identify a uniform archived allowance on V only. Never fit arbitrary factors."""
    candidates = {1., 1.02}
    variants = {r["hoops"].get("both_tension_faces", False) for r in rows}
    _check(len(variants) == 1 and type(next(iter(variants))) is bool, "Mixed beam tension-face rules")
    both = variants.pop()
    for r in rows:
        v = max(r["V_analysis_kN"], r["V_capacity_kN"], r.get("V_brace_pull_kN", 0.))
        faces = [rc.Face(*r[k]) for k in ("top", "bottom")]
        if not both:
            faces = [min(faces, key=lambda f: f.area)]
        d = min(rc.effective_depth(1000., face, 41.) for face in faces)
        stress = r["hoops"]["stress_MPa"]
        candidates = {k for k in candidates
                      if math.isclose(stress, (k*v + 1.6*r["T_kNm"]/.55)/(.55*d))}
    _check(len(candidates) == 1, "Unknown, mixed or ambiguous saved shear allowance")
    return candidates.pop()


def _beams(rows, payload, shear_factor):
    # The frozen .54 study and the current .60 sensitivity must never mask the .30 comparator.
    vertical = math.pi * (406.4 - 20) * 20 * 345 / 1000 * 3.8 / math.hypot(3, 3.8)
    middle = {r["beam"]: r for r in rows if "apex_node" in r}
    spans = beam_zones(payload, {r["apex_node"] for r in middle.values()})
    arms = {s["beam"]: (s["apex_m"] - s["start_m"] - (s["half_width_m"][0] or 0),
                        s["end_m"] - s["apex_m"] - (s["half_width_m"][1] or 0))
            for s in spans if "apex_node" in s}
    _check(len(middle) == 56 and middle.keys() == arms.keys(), "Missing brace apex")
    saved = 1 - next(iter(middle.values()))["brace_pull_kN"] / vertical
    _check(all(math.isclose(r["brace_pull_kN"], (1-saved)*vertical) for r in middle.values()), "Mixed pull")
    output = {}
    for label, share in (("archive", saved), ("residual60", .60), ("residual30", .30)):
        demands = {b: _demand(r, arms[b], share, vertical) for b, r in middle.items()}
        stresses, links = [], []
        for r in rows:
            _check((r["width_mm"], r["depth_mm"], r["fck_MPa"]) == (550, 1000, 45), r["beam"])
            floor = demands.get(r["beam"], (0, 0))[0]
            v = shear_factor * max(floor, r["V_analysis_kN"], r["V_capacity_kN"])
            faces = sorted([rc.Face(*r[k]) for k in ("top", "bottom")], key=lambda f: f.area)
            hoops = [rc.select_beam_hoops(v, r["T_kNm"], width=550, depth=1000, edge=41, tension=face,
                     fck=45, fy=500, hinge=r["zone"] != "MIDDLE" or bool(floor),
                     smallest_bar=min(f.diameter for f in faces), tie_centre=31) for face in faces]
            if label == "archive":
                peak = max(h["stress_MPa"] for h in hoops) if r["hoops"].get("both_tension_faces") else hoops[0]["stress_MPa"]
                _check(math.isclose(peak, r["hoops"]["stress_MPa"]), r["beam"])
                _check(math.isclose(r["hoops"]["provided_mm2_per_m"], rc.bar_area(r["hoops"]["hoop_mm"])
                                    * r["hoops"]["legs"] * 1000 / r["hoops"]["spacing_mm"]), r["beam"])
            stresses.append(max(h["stress_MPa"] / h["stress_limit_MPa"] for h in hoops))
            links.append(max(h["needed_mm2_per_m"] for h in hoops) / r["hoops"]["provided_mm2_per_m"])
        output[label] = dict(residual=share, pull_kN=vertical * (1-share),
                             moment=_count([u for _, u in demands.values()]),
                             equivalent_shear=_count(stresses), hoop_area=_count(links))
    return output


def _count(values):
    _check(values and all(math.isfinite(v) and v >= 0 for v in values), "Invalid ratios")
    return dict(checked=len(values), flags=sum(v > 1 for v in values), peak=max(values))


def _member_checks(data):
    checks = {}
    for group, table in data["summary"].items():
        rows = data[group]
        _check(len(rows) == table["designed"], group)
        if not rows and group == "braces":
            checks[group] = dict(checked=0, flags=0, peak=None)
        elif group == "joints":
            checks[group] = dict(checked=len(rows), flags=sum(r["joint_shear"] == "FAIL"
                                  or r["strong_column"] == "FAIL" for r in rows))
        else:
            checks[group] = _count([r["use"] for r in rows])
            _check(math.isclose(checks[group]["peak"], table["highest_use"]), group)
        checks[group]["archive_flags"] = table["not_satisfied"]
    return checks


def audit(outputs, *, corrected=False):
    """Check existing archives without solving. [REF docs/source/components/nbc105/net550_screen.py.md]"""
    root = Path(outputs) / "Common550_CHS406x20_P36"
    trial = _folder(outputs, corrected)
    checks, common, runtime, design_tools = {}, None, None, {}
    for i, name in enumerate(NAMES):
        base = root / name
        diag = base / "09_SOFTWARE_DIAGNOSTICS"
        design = _design(diag, corrected)
        _check(design, f"Missing matching reinforcement for {name}, corrected={corrected}")
        data = _read(design)
        if common is None:
            common, stamp = data, design.parent.name
        _check(design.parent.name == stamp and data["common_bars"]["layouts"] == list(NAMES)
               and all(len(data[k]) == n and data[k] == common[k] for k, n in COMMON.items()), design)
        _check(len(data["braces"]) == BRACES[i] and sum(r["legs"] for r in data["dampers"]) == DEVICES[i], name)
        cases = _cases(base, corrected)
        results = _sources(base, design, data, i, cases)
        reference, fingerprints = _runtime(base, trial, corrected, results["model_sha256"], _hash(base / CONFIG))
        if not corrected:
            _check(reference["design"] == stamp and reference["design_sha256"] == results["design_sha256"], name)
        else:
            # Bar selection can change between exports without changing any OpenSees force.
            # Preserve those differences as a HOLD, independently of the solver checks.
            design_tools[name] = fingerprints.pop("nbc105/reinforcement_design.py")
        runtime = runtime or fingerprints
        _check(runtime == fingerprints, f"Inconsistent runtime in {name}")
        payload = _read(base / MODEL)
        walls = Counter((q["properties"]["thickness"], q["properties"].get("steel_plate_m"))
                        for q in payload["shells"] if q["category"] == "SHEAR WALL")
        _check(walls == {(0.6, .036): 3200, (0.6, None): 200}, walls)
        if i == 1:
            shear_factor = _saved_shear_factor(data["beams"])
            pull = _beams(data["beams"], payload, shear_factor)
        job, jobs, gravity_path = _job(base, cases, results["model_sha256"])
        gravity = _read(gravity_path)
        total = -sum(v[2] for loads in payload["unfactored_patterns"].values() for v in loads.values())
        _check(gravity["ok"] and abs(total-gravity["applied_downward_load_kN"]) < .001
               and abs(gravity["global_vertical_residual_kN"]) < .001, name)
        checks[name] = dict(**results, gravity_kN=total, jobs=jobs, job=job, gravity_run=gravity_path.parent.name,
                            wall_peak_history_use=max((r.get("elastic_history_use") or 0 for r in data["walls"]), default=0)
                            if data["piers_follow_elastic_history"] else None,
                            approved=data["approved"], histories=data["common_bars"]["elastic_histories"],
                            member_checks=_member_checks(data), dampers=data["dampers"])
    def flags(group, key):
        return _count([r[key] for r in common[group] if r.get(key) is not None])
    condition = "net 564 mm" if corrected else "full 600 mm"
    return dict(source=stamp, layouts=checks, pull=pull, saved_beam_shear_factor=shear_factor,
                wall_concrete=NET if corrected else "GROSS_PLUS_STEEL",
                design_tool_sha256=design_tools, design_tool_mismatch=len(set(design_tools.values())) > 1,
                status="HOLD",
                runtime_sha256=runtime, ancillary_failures={k: [j for j, s in v["jobs"].items() if s != "DONE"]
                                                            for k, v in checks.items()},
                uncapped_275={k: flags(k, "full_rule_use") for k in ("beams", "columns")},
                is_16700={k: flags(k, "is_shear_use") for k in ("walls", "coupling_beams")},
                local_piers_under_four=sum(r["length_over_thickness"] < 4 for r in common["walls"]),
                end_steel_over_four_percent=sum(r["more_end_steel_than_4_percent"] for r in common["walls"]),
                scope=f"Common RC rows repeat by layout. DKGQ floor, first-order, {condition} cracked concrete + P36. "
                      "Source identity and checksums do not establish a re-solve or approval. 9.99 ratios are capped. "
                      "Pull changes hold actions and bars fixed. FVD rows come from the separate reduced study.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("--corrected", action="store_true", help="Use BESIDE_PLATE and 564 mm RC designs")
    parser.add_argument("--inventory", action="store_true", help="Show counts without writing")
    args = parser.parse_args()
    if args.inventory:
        print(json.dumps(readiness(args.outputs, corrected=args.corrected), indent=2))
    else:
        text = json.dumps(audit(args.outputs, corrected=args.corrected), indent=2, allow_nan=False)
        dest = _folder(args.outputs, args.corrected) / "Screen/Summary.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            print(f"Preserved {dest}. Verified summary follows.\n{text}")
        else:
            with dest.open("x", encoding="utf-8") as f:
                f.write(text + "\n")
