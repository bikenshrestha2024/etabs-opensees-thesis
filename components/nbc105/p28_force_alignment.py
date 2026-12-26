"""One-pass check of the six R84 force extrema, their source cases and design receipts.
[REF docs/validation/P28_MOVE.md]
"""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file
from components.nbc105.p28_r84_review import LINEAR_FOLDER

CHANNELS = {"Frames": "N, Vy, Vz, T, My, Mz", "Walls": "Piers and coupling beams"}
STAGES = {
    ("ULS", "Gravity"): 1,
    ("ULS", "ESM"): 16,
    ("ULS", "MRSM"): 16,
    ("SLS", "ESM"): 8,
    ("SLS", "MRSM"): 8,
}


def _extrema(cards, values, fields):
    """Check both the value and the case named in the official envelope. Allow equal peaks."""
    stack = np.stack(list(values.values()))
    require(np.isfinite(stack).all(), "non-finite raw action")
    lookup = {name: i for i, name in enumerate(values)}
    results = []
    for side, arr in (("min", stack.min(axis=0)), ("max", stack.max(axis=0))):
        for j, field in enumerate(fields):
            col = field + "_" + side
            official = np.array([float(r[col]) for r in cards])
            cases = np.array([lookup[r[col + "_case"]] for r in cards])
            tagged = stack[cases, np.arange(len(cards)), j]
            require(np.isfinite(official).all(), "non-finite published action")
            delta = np.maximum(abs(arr[:, j] - official), abs(tagged - official))
            k = int(np.argmax(delta))
            results.append(
                {
                    "channel": field,
                    "side": side,
                    "cuts": len(cards),
                    "cases": len(values),
                    "over_1e_9": int((delta > 1e-9).sum()),
                    "max_error": float(delta[k]),
                    "example_member": cards[k]["member"],
                    "example_case": cards[k][col + "_case"],
                }
            )
    return results


def _raw(p, identity, case, fields, scope):
    with p.open(encoding="utf-8-sig", newline="") as stream:
        source = csv.reader(stream)
        require(tuple(next(source)[-6:]) == fields, "channel order")
        entries = list(source)
    require(
        len(entries) == len(identity)
        and all(
            r[0] == case and r[-7] == scope and r[1:-7] == ref
            for r, ref in zip(entries, identity, strict=True)
        ),
        "wrong member, cut or scope in " + case,
    )
    return np.asarray([r[-6:] for r in entries], dtype=float)


def _envelopes(study, folder, name, recorders, connections):
    for family, channel in CHANNELS.items():
        blocks = defaultdict(list)
        for row in rows(folder / (name + "_" + family + ".csv")):
            blocks[row["state"], row["method"]].append(row)
        require(set(blocks) == set(STAGES), "missing method")
        for key, n in STAGES.items():
            state, method = key
            cards = blocks.pop(key)
            fields = tuple(k[:-4] for k in cards[0] if k.endswith("_min"))
            require(len(fields) == 6, "incomplete envelope")
            ids = [list(r.values())[2:-24] for r in cards]
            require(
                len(set(map(tuple, ids))) == len(cards), "duplicate station or layer"
            )
            scope = (
                "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT"
                if method == "MRSM"
                else "CONCURRENT_SIGNED_STATIC_ACTIONS"
            )
            values = {}
            for r in recorders:
                if (
                    r["layout"] != name
                    or r["channel"] != channel
                    or r["state"] != state
                ):
                    continue
                c = r["case"]
                if not (
                    c.startswith(method + "_")
                    if method != "Gravity"
                    else c == "ULS_GRAVITY"
                ):
                    continue
                p = Path(r["file"]).resolve()
                require(
                    p.is_relative_to((study / name).resolve())
                    and r["status"] == "Saved"
                    and c not in values,
                    "wrong source",
                )
                values[c] = _raw(p, ids, c, fields, scope)
            require(len(values) == n, "missing combinations")
            if family == "Frames" and state == "ULS":
                for rec in cards:
                    if rec["kind"] == "BRACE" and rec["cut"] == "I+":
                        connections[method, rec["member"]] = rec
            for result in _extrema(cards, values, fields):
                yield {
                    "layout": name,
                    "state": state,
                    "method": method,
                    "family": family,
                    "scope": scope,
                    **result,
                }


def _braces(folder, name, legs, connections, chs):
    legs = [p for p in legs if p["layout"] == name]
    if not legs:
        return
    chs_by = {r["brace"]: r for r in rows(chs / name / "CHS.csv")}
    for method in ("ESM", "MRSM"):
        checks = {
            r["member"]: r
            for r in rows(folder / (name + "_" + method + "_Checks.csv"))
            if r["group"] == "braces"
        }
        require(
            set(checks) == set(chs_by) == {r["brace"] for r in legs}, "brace membership"
        )
        for r in legs:
            num = r["brace"]
            src = connections[method, num]
            trial = chs_by[num]
            require(
                src["tag"] == trial["tag"] and src["section"] == r["section"],
                "brace tag",
            )
            comp = max(0, -float(src["P_kN_min"]))
            tensile = max(0, float(src["P_kN_max"]))
            ratio = max(comp / float(r["buckling_kN"]), tensile / float(r["yield_kN"]))
            design = float(checks[num]["peak_use"])
            require(np.isfinite([ratio, design]).all(), "non-finite ratio")
            code = "ESM_ULS" if method == "ESM" else "MRSM_ULS_bound"
            yield {
                "layout": name,
                "method": method,
                "brace": num,
                "tag": src["tag"],
                "cut": "I+",
                "R84_compression_kN": comp,
                "case": src["P_kN_min_case"],
                "R84_tension_kN": tensile,
                "effective_m": r["effective_length_m"],
                "alpha": r["buckling_alpha"],
                "buckling_kN": r["buckling_kN"],
                "yield_kN": r["yield_kN"],
                "reconstructed": ratio,
                "published": design,
                "difference": ratio - design,
                "CHS_comparison": code,
                "CHS_section": trial["section"],
                "CHS_length_m": r["length_m"],
                "CHS_compression_kN": trial[code + "_C_kN"],
                "CHS_IS_kN": trial["IS_compression_kN"],
                "CHS_IS_use": trial[code + "_IS"],
                "CHS_AISC_use": trial[code + "_AISC"],
                "scope": "Separate second-order trial, changed sections and weights",
            }


def _elastic(study, name, model):
    results = []
    for file in sorted(
        (study / name / "06_LINEAR_TIME_HISTORY/MEMBER_CHECK").glob(
            "*/Elastic_Member_Check.json"
        )
    ):
        report = json.loads(file.read_bytes())
        if report["model_sha256"] != model:
            continue
        stamp = report["design"]
        require(stamp.replace("_", "").isdigit(), "design ID")
        design = (
            study
            / name
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
            / stamp
            / "Reinforcement_Design.json"
        )
        if not design.is_file():
            continue
        require(json.loads(design.read_bytes())["model_sha256"] == model, "LTHA design")
        uses = rows(file.with_name("Elastic_Member_Use.csv"))
        peak = max(uses, key=lambda r: float(r["use"]))
        single = max(uses, key=lambda r: float(r["largest"]))
        results.append(
            {
                "layout": name,
                "model": model,
                "design": stamp,
                "design_sha256": sha256_file(design),
                "batch": file.parent.name,
                "orientation": report["orientation"],
                "damping": report["damping"],
                "records": len(report["records"]),
                "entries": len(uses),
                "peak_use": peak["use"],
                "governing": peak["member"],
                "over": sum(float(r["use"]) > 1 for r in uses),
                "single_peak": single["largest"],
                "single_over": sum(float(r["largest"]) > 1 for r in uses),
                "single_record": single["record"],
                "single_member": single["member"],
                "dampers": report["dampers"],
                "approved": report["approved"],
            }
        )
    return results


def _changed_strengths(layout, design, digest):
    from components.nbc105.rc_section_design import hoop_shear
    from components.nonlinear_time_history.record_demands import (
        FRAME_TAG,
        shear_strengths,
    )

    limits = shear_strengths(design)
    tags_seen = set()
    for r in design["beams"]:
        old = max(r["V_analysis_kN"], r["V_capacity_kN"])
        anchored = hoop_shear(r)
        tags = [FRAME_TAG + x for x in r["segments"]]
        require(
            not tags_seen.intersection(tags) and len(set(tags)) == len(tags),
            "duplicate segment",
        )
        tags_seen.update(tags)
        if anchored <= old:
            continue
        width = r["width_mm"]
        stress = r["hoops"]["stress_MPa"]
        twist = 1.6 * r["T_kNm"] / (width / 1000)
        scale = (old + twist) / (anchored + twist)
        depth = (anchored + twist) * 1000 / (width * stress)
        require(
            0 < depth <= r["depth_mm"] and len({limits[tag] for tag in tags}) == 1,
            "inconsistent hoop depth",
        )
        yield {
            "layout": layout,
            "design_sha256": digest,
            "beam": r["beam"],
            "zone": r["zone"],
            "tags": " ".join(map(str, tags)),
            "analysis_kN": r["V_analysis_kN"],
            "sway_kN": r["V_capacity_kN"],
            "brace_pull_kN": anchored,
            "torque_kNm": r["T_kNm"],
            "old_depth_mm": depth * scale,
            "depth_mm": depth,
            "old_limit_kN": limits[tags[0]] * scale,
            "limit_kN": limits[tags[0]],
        }
    require(len(tags_seen) == 3300, "missing beam segments")


def _common_checks(rec, design, diag):
    """Compare the shared steel using fixed bars. Keep uncapped and IS results out of the primary count."""
    groups = ("beams", "columns", "walls", "coupling_beams")
    steel = {key: design[key] for key in groups}
    signature = hashlib.sha256(json.dumps(steel, sort_keys=True).encode()).hexdigest()
    sources = []
    for file in sorted((diag / "COMBINATION_CHECK").glob("*/Combination_Check.json")):
        j = json.loads(file.read_bytes())
        if (j["model_sha256"], j["design"]) == (rec["model"], rec["design"]):
            sources.append((file, j))
    require(len(sources) == 1, "missing or ambiguous combination receipt")
    file, j = sources[0]
    results = j["rows"]
    require(
        not j["missing"] and len(set(design["combinations"])) == 49,
        "incomplete design combinations",
    )
    expected = {
        "RC beams": len(design["beams"]),
        "RC columns": len(design["columns"]),
        "Shear wall piers": len(design["walls"]),
        "Coupling beams": len(design["coupling_beams"]),
    }
    if design["braces"]:
        expected["Steel braces"] = len(design["braces"])
    buckets = defaultdict(set)
    for row in results:
        name = row["case"]
        method = "Gravity" if name == "ULS_GRAVITY" else name.split("_")[0]
        buckets[(row["state"], method)].add(name)
        require(
            expected[row["group"]] == row["checked"]
            and 0 <= row["passed"] <= row["checked"]
            and np.isfinite(row["highest_use"]),
            "incomplete member counts",
        )
    require(
        {k: len(v) for k, v in buckets.items()}
        == {k: (n + 1) // 2 for k, n in STAGES.items()}
        and len(results)
        == len({(r["case"], r["group"]) for r in results})
        == 25 * len(expected),
        "wrong combination groups",
    )
    info = {
        "layout": rec["layout"],
        "model": rec["model"],
        "design": rec["design"],
        "design_sha256": rec["design_sha256"],
        "common_rc_sha256": signature,
        "check_sha256": sha256_file(file),
    }
    trace = [{**info, **r} for r in results]
    sensitivities = []
    for family, member, rule in (
        ("beams", "beam", "full_rule_use"),
        ("columns", "column", "full_rule_use"),
        ("walls", "pier", "is_shear_use"),
        ("coupling_beams", "beam", "is_shear_use"),
    ):
        for item in design[family]:
            use = item.get(rule)
            if use is None:
                continue
            require(np.isfinite(use), "nonfinite sensitivity")
            if use > 1:
                sensitivities.append(
                    {
                        "common_rc_sha256": signature,
                        "scope": "M0-M6 common envelope",
                        "family": family,
                        "member": item[member],
                        "zone": item.get("zone", ""),
                        "rule": rule,
                        "use": use,
                    }
                )
    return trace, sensitivities


def _shortening(clear_m, shortening_mm):
    """Apply the current production brace rule to the saved motion, in mm."""
    from components.nbc105 import p28_leg as leg

    b, t = leg.OPTIONS["R84"]
    limits = leg.bb.deformation_limits(
        {
            "width_m": 0.35,
            "wall_m": 0.016,
            "ribs_m": (b / 1000, t / 1000),
            "yield_kN": leg.AREA * leg.FY / 1000,
        },
        clear_m,
    )
    plastic = max(0.0, shortening_mm - limits["buckling_mm"])
    return {
        "clear_m": clear_m,
        "shortening_mm": shortening_mm,
        "elastic_mm": limits["buckling_mm"],
        "plastic_mm": plastic,
        "whole_section_width_use": limits["whole_section_use"],
        "allowance_mm": limits["shortening_mm"],
        "use": plastic / limits["shortening_mm"],
    }


def brace_windows(source):
    """Separate whole-section response from panel-only alternatives. [REF docs/validation/P28_MOVE.md]"""
    lengths = defaultdict(set)
    for r in rows(source / "Brace_basis.csv"):
        lengths[r["layout"]].add(round(float(r["effective_m"]), 10))
    summary = []
    for sample in rows(source / "Sampled.csv"):
        if sample["study"] != "R84" or not sample.get("brace"):
            continue
        # Only identical lengths permit inferring the governing R84 leg from peak shortening.
        candidates = lengths[sample["layout"]]
        require(
            len(candidates) == 1, "different brace lengths require per-leg histories"
        )
        clear = next(iter(candidates))
        summary.append(
            {
                **{
                    key: sample[key]
                    for key in (
                        "layout",
                        "run",
                        "event",
                        "brace",
                        "brace_t_s",
                        "through_s",
                        "shortening_unrestrained",
                        "shortening_restrained",
                    )
                },
                **_shortening(clear, -float(sample["min_extension_mm"])),
            }
        )
    if summary:
        save(source / "Whole_face.csv", summary)


def beam_limits(study, source):
    """Trace every R84 shear limit affected by the brace pull correction. [REF docs/validation/P28_MOVE.md]"""
    selected = matched(source)
    audit = []
    trace = []
    extra = None
    for rec in selected:
        design = (
            study
            / rec["layout"]
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
            / rec["design"]
            / "Reinforcement_Design.json"
        )
        require(sha256_file(design) == rec["design_sha256"], "design changed")
        content = json.loads(design.read_bytes())
        audit.extend(_changed_strengths(rec["layout"], content, rec["design_sha256"]))
        data, flags = _common_checks(rec, content, design.parents[2])
        require(extra is None or flags == extra, "different sensitivity envelopes")
        trace.extend(data)
        extra = flags
    require({r["layout"] for r in audit} == set(NAMES), "incomplete pull check")
    require(
        len({r["common_rc_sha256"] for r in trace}) == 1, "RC reinforcement differs"
    )
    save(source / "Common_checks.csv", trace)
    if extra:
        save(source / "Separate_flags.csv", extra)
    save(source / "Hoop_limits.csv", audit)


def build(root, out):
    """Reconcile R84 end actions and elastic member evidence without re-solving. [REF docs/validation/P28_MOVE.md]"""
    study = Path(root).resolve().with_name("Common480_SHS350x16_R84x15_P28")
    folder = study / "Linear_review" / LINEAR_FOLDER
    source = out / "R84"
    identity = {
        r["layout"]: r["model"]
        for r in rows(source / "Layouts.csv")
        if r["study"] == "R84"
    }
    records = rows(folder / "Recorders.csv")
    legs = rows(folder / "Braces.csv")
    forces = []
    comparison = []
    elastic = []
    devices = []
    cards = {r["layout"]: r["design_sha256"] for r in rows(source / "Materials.csv")}
    for name in NAMES:
        print("Checking saved actions", name, flush=True)
        conn = {}
        forces.extend(_envelopes(study, folder, name, records, conn))
        comparison.extend(_braces(folder, name, legs, conn, out / "Members"))
        response = _elastic(study, name, identity[name])
        elastic.extend(response)
        response = [r for r in response if r["design_sha256"] == cards[name]]
        if response:
            design = (
                study
                / name
                / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
                / response[-1]["design"]
                / "Reinforcement_Design.json"
            )
            devices.extend(
                {
                    k: r[k]
                    for k in (
                        "layout",
                        "legs",
                        "Cd",
                        "alpha",
                        "K_kN_m",
                        "design_force_kN",
                        "design_stroke_mm",
                        "rated_force_kN",
                        "rated_stroke_mm",
                        "force_use",
                        "demand_from",
                    )
                }
                for r in json.loads(design.read_bytes())["dampers"]
            )
    require(len(comparison) == 592 and len(forces) == 840, "incomplete evidence")
    save(source / "Channels.csv", forces)
    save(source / "Brace_basis.csv", comparison)
    require(
        {d["layout"] for d in devices} == {"M2", "M4", "M6"} and len(devices) == 3,
        "incomplete R84 devices",
    )
    save(source / "Elastic.csv", elastic)
    save(source / "FVD.csv", devices)
    beam_limits(study, source)
    brace_windows(source)
    print("Mismatched extrema", sum(r["over_1e_9"] for r in forces), flush=True)


def matched(folder):
    """Require the same model and reinforcement before comparing histories. [REF docs/validation/P28_MOVE.md]"""
    models = {
        r["layout"]: r["model"]
        for r in rows(folder / "Layouts.csv")
        if r["study"] == "R84"
    }
    assignments = rows(folder / "Materials.csv")
    cards = {(r["layout"], r["model_sha256"], r["design_sha256"]) for r in assignments}
    require(
        set(models) == set(NAMES)
        and len(cards) == len(NAMES)
        and {(n, m) for n, m, _ in cards} == set(models.items()),
        "R84 material assignment mismatch",
    )
    require(
        {
            (r["layout"], r["model_sha256"], r["design_sha256"])
            for r in rows(folder / "Bars.csv")
        }
        == cards,
        "R84 bar mismatch",
    )
    candidates = [
        r
        for r in rows(folder / "Elastic.csv")
        if (r["layout"], r["model"], r["design_sha256"]) in cards
        and r["orientation"] == "XY"
        and float(r["damping"]) == 0.05
        and int(r["records"]) == 8
    ]
    require(
        len(candidates) == len(NAMES)
        and {r["layout"] for r in candidates} == set(NAMES),
        "R84 elastic batch mismatch",
    )
    require(
        all(
            (r["layout"], models[r["layout"]], r["design_sha256"]) in cards
            for r in rows(folder / "Runs.csv")
            if r["study"] == "R84" and r["design_sha256"]
        ),
        "R84 history design mismatch",
    )
    return candidates
