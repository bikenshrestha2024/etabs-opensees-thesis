"""Read-only check of coupling hinge rotation and its dimensionless use.
[REF docs/source/components/nbc105/chs457_history.py.md]
"""

import math
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np

from components.nbc105 import p28_history as history
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file
from components.nbc105.p28_r84_review import export, series
from components.nbc105.p28_run_index import classify, manifests, read, state_channels
from components.nonlinear_time_history import wall_coupling_checks as wc
from components.sections import coupling_beam_hinge as hinge


def _turn(slip, span, a, b):
    """Follow the saved report's slip / span convention, without rounding or clipping."""
    require(
        all(math.isfinite(v) for v in [slip, span, a, b]) and span > 0 and 0 < a < b,
        "invalid hinge",
    )
    rad = abs(slip) / span
    return {
        "slip_mm": 1000 * abs(slip),
        "span_m": span,
        "rotation_rad": rad,
        "rotation_mrad": 1000 * rad,
        "plateau_rad": a,
        "loss_rad": b,
        "plateau_use": rad / a,
        "loss_use": rad / b,
        "slip_at_plateau_reference_mm": a * span * 1000,
    }


def _summary(items):
    absolute = max(items, key=lambda x: x["rotation_rad"])
    relative = max(items, key=lambda x: x["plateau_use"])
    return {
        "peak_beam": absolute["beam"],
        "max_rotation_rad": absolute["rotation_rad"],
        "use_beam": relative["beam"],
        "max_plateau_use": relative["plateau_use"],
        "past_plateau": sum(z["plateau_use"] > 1 for z in items),
        "past_loss": sum(z["loss_use"] > 1 for z in items),
    }


def _archive(loc):
    path = loc / "Coupling_Beam_Checks.csv"
    if not path.exists():
        return []
    saved = rows(path)
    checks = {x["beam"]: x for x in saved}
    order = read(loc / "Wall_Coupling_Targets.json")["hinges"]
    require(
        len(order) == len(saved) == len(checks) == len(set(order)) == 100
        and set(checks) == set(order),
        "hinge tags",
    )
    # First of six deformation components is the local zeroLength shear slip.
    slips = wc._peaks(loc / wc.HINGE_SLIP, len(order))[:, 0]
    spans = {}
    index = loc / "Member_History_Index.json"
    if index.exists():
        g = next(
            (g for g in read(index)["groups"] if g["category"] == "COUPLING BEAM"), None
        )
        if g and g.get("length_m"):
            spans = dict(zip(g["members"], g["length_m"], strict=True))
    if not spans:
        strength = loc.parents[1] / "Coupling_Beam_Strength.json"
        if strength.exists():
            spans = dict.fromkeys(order, read(strength)["geometry"]["ln_m"])
    result = []
    for n, s in zip(order, slips, strict=True):
        row = checks[n]
        value = float(row["hinge_rotation_rad"])
        span = spans.get(n)
        # Old cases without a span in their recorder retain only the reported angle.
        turn = _turn(
            float(s) if span else value,
            span or 1.0,
            float(row["plateau_rad"]),
            float(row["strength_loss_rad"]),
        )
        if span is None:
            turn.update(
                slip_mm=1000 * abs(float(s)), span_m="", slip_at_plateau_reference_mm=""
            )
        require(
            math.isclose(turn["rotation_rad"], value, abs_tol=1e-9, rel_tol=2e-6),
            "hinge slip",
        )
        result.append(
            {
                "beam": n,
                "storey": row["storey"],
                "bay": row["bay"],
                "screen": row["screen"],
                "evidence": "PEAK_AND_SPAN" if span else "REPORTED_ANGLE",
                **turn,
            }
        )
    return result


def _backbone(vn, geometry, prop, doc, plan):
    """Separate the unshifted report reference from the actual positive envelope."""
    length = geometry["ln_m"]
    width = geometry["tw_m"]
    depth = geometry["depth_m"]
    bf, sf = hinge.stiffness_factors(length / depth, doc["basis"])
    kb = hinge.beam_shear_stiffness(
        e_kpa=prop["E"],
        nu=prop["nu"],
        ln_m=length,
        depth_m=depth,
        tw_m=width,
        bending_factor=bf,
        shear_factor=sf,
    )
    bb = hinge.shear_hinge_backbone(
        vn_kN=vn,
        ln_m=length,
        depth_m=depth,
        tw_m=width,
        fc_cylinder_mpa=geometry["fck_mpa"],             # the archived R84 runs put the cube strength here, and this reader repeats their law
        k_beam_kN_per_m=kb,
        rigidity=plan["hinge_stiffness"],
    )
    kind, args = hinge.hinge_material(bb["points"], plan["hinge_pinching"])
    sy, plateau, loss = [x[0] * 1000 for x in bb["points"]]
    return bb["table5"], {
        "material": kind,
        "yield_mm": sy,
        "backbone_plateau_mm": plateau,
        "backbone_loss_mm": loss,
        "pinching4_gK_gD_gF_all_zero": all(v == 0 for v in args[11:26])
        if kind == "Pinching4"
        else "",
    }


def _current(folder, loc, card, info, summary):
    """Bind R84 to its own model, bars and design strength file before reading the live prefix."""
    cfg = read(folder / "Nonlinear_RC_Config.json")
    strength = folder / "Coupling_Beam_Strength.json"
    design_path = folder / "Reinforcement_Design.json"
    strength_hash = sha256_file(strength)
    doc = read(strength)
    plan = card["plan"]
    require(
        sha256_file(folder.parents[2] / "OpenSees_Complete_Model_Data_V118.json")
        == cfg["expected_model_sha256"]
        == card["model_sha256"]
        == doc["model_data_sha256"]
        and sha256_file(folder.parents[2] / "OpenSees_Complete_Model_Config_V118.json")
        == card["config_sha256"]
        == doc["model_config_sha256"]
        and strength_hash == cfg["coupling_beam_demand_sha256"]
        and sha256_file(design_path) == cfg["expected_reinforcement_sha256"]
        and cfg["pair_id"] == plan["event"]
        and cfg["orientations"] == [plan["orientation"]]
        and cfg["limit_state"] == plan["limit_state"]
        and plan["coupling_beams"] == "HINGE"
        and plan["hinge_pinching"] == cfg["coupling_beam_hinge_pinching"]
        and plan["hinge_stiffness"] == cfg["coupling_beam_hinge_stiffness_factor"],
        "mismatched case",
    )
    model = read(folder.parents[2] / "OpenSees_Complete_Model_Data_V118.json")
    prop = {str(m["object"]): m["properties"] for m in model["shells"]}
    geometry = doc["geometry"]
    span, depth = geometry["ln_m"], geometry["depth_m"]
    headers, values = series(loc / "Coupling_Beam_History.csv")
    targets = read(loc / "Wall_Coupling_Targets.json")["hinges"]
    details = {str(row["object"]): row for row in doc["lintels"]}
    require(
        len(targets) == len(details) == len(set(targets)) == 100
        and set(details) == set(targets)
        and headers
        == ["time_s", *(v for n in targets for v in (f"L{n}_V_kN", f"L{n}_slip_m"))],
        "wrong targets",
    )
    through = info["achieved_s"]
    n = int(np.searchsorted(values[:, 0], through + 1e-6, "right"))
    require(n > 1, "short trace")
    if summary:
        require(
            n == len(values) == summary["completion_gate"]["accepted_states"]
            and math.isclose(values[-1, 0], through, abs_tol=1e-6),
            "truncated history",
        )
    result = []
    for j, name in enumerate(targets):
        rec = details[name]
        vn = (
            rec["vu_kN"] / 0.87
        )  # lintel_diagonal_design.diagonal_design with the supplied diagonal strength
        table, backbone = _backbone(vn, geometry, prop[name], doc, plan)
        signal = values[:n, 2 * j + 2]
        idx = int(np.abs(signal).argmax())
        turn = _turn(float(signal[idx]), span, table["a"], table["b"])
        result.append(
            {
                "beam": name,
                "storey": rec["story"],
                "bay": rec["bay"],
                "evidence": "PREFIX",
                "peak_time_s": float(values[idx, 0]),
                "shear_at_peak_kN": float(values[idx, 2 * j + 1]),
                "Vn_kN": vn,
                "trace_rad": turn["rotation_rad"],
                **backbone,
                **turn,
            }
        )
    info.update(
        samples=n,
        sample_s=float(values[n - 1, 0]),
        input_hash=strength_hash,
        design_hash=cfg["expected_reinforcement_sha256"],
        history_hash=sha256(values[:n].tobytes()).hexdigest(),
        bending_factor=hinge.stiffness_factors(span / depth, doc["basis"])[0],
    )
    return result


def _member_counts(records):
    """Older runs have storey summaries and may lack constitutive event channels."""
    keys = ("ELASTIC", "YIELDED", "CORE_STRAIN_LIMIT")
    totals = []
    for family in sorted({r["category"] for r in records}):
        group = [r for r in records if r["category"] == family]
        require(
            len({x["storey"] for x in group}) == len(group)
            and all(sum(int(x[k]) for k in keys) == int(x["members"]) for x in group),
            "archive counts",
        )
        totals.append(
            {
                "family": family,
                "segments": sum(int(x["members"]) for x in group),
                **{"member_" + k: sum(int(x[k]) for x in group) for k in keys},
            }
        )
    return totals


def _review(path, root, info):
    folder = path.parent
    card = read(path)
    plan = card["plan"]
    require(
        card["layout"] == info["layout"] and plan["orientation"] in ("XY", "YX"),
        "run identity",
    )
    status, s = classify(folder, card)
    loc = folder / "NONLINEAR_RC" / plan["orientation"]
    info.update(
        level=plan["level"],
        orientation=plan["orientation"],
        event=plan["event"],
        state=plan["limit_state"],
        start_s=plan.get("start_s", ""),
        requested_s=plan["duration_s"],
        model=card["model_sha256"],
        pinching=plan.get("hinge_pinching", ""),
        status=status,
    )
    if (folder / "Failed.json").exists():
        require(not s, "conflicting receipts")
        info.update(status="FAILED")
        return [], [], []
    if plan["level"] != "NONLINEAR_RC":
        return [], [], []
    perf = loc / "Transient_Performance.json"
    if perf.exists():
        info.update(
            achieved_s=read(perf)["physical_time_s"],
            progress_utc=datetime.fromtimestamp(
                perf.stat().st_mtime, timezone.utc
            ).isoformat(timespec="seconds"),
        )
    if s:
        info.update(
            achieved_s=s["completion_gate"]["achieved_time_s"],
            receipt=sha256_file(folder / "Completed.json"),
            energy=s.get("energy_balance_status", ""),
            drift_X_pct=100 * s["max_story_drift_X"],
            drift_Y_pct=100 * s["max_story_drift_Y"],
        )
    checks = _archive(loc)
    flags = []
    states = []
    if path.parents[4] == root:
        trace = _current(folder, loc, card, info, s)
        if s:
            require(
                len(checks) == len(trace) and status in ("FULL", "WINDOW"),
                "missing completion",
            )
            for row, live in zip(checks, trace, strict=True):
                require(
                    row["beam"] == live["beam"]
                    and all(
                        math.isclose(live[k], row[k], abs_tol=1e-10, rel_tol=1e-5)
                        for k in ("rotation_rad", "plateau_rad", "loss_rad")
                    ),
                    "trace disagreement",
                )
                row.update(
                    {k: v for k, v in live.items() if k not in row},
                    evidence="HISTORY_AND_PEAK",
                )
            _, states, _ = state_channels(folder, info)
            run = history.result_book.load_run(folder)
            _, flags = history.envelope(
                history.demands.member_rows(
                    run, read(folder / "Reinforcement_Design.json")
                )
            )
            info.update(
                main_over=sum(not x["side"] for x in flags),
                side_over=sum(x["side"] for x in flags),
            )
        else:
            checks = trace
    elif s and (loc / "Member_States_by_Storey.csv").is_file():
        states = _member_counts(rows(loc / "Member_States_by_Storey.csv"))
    if checks:
        info.update(_summary(checks), source=checks[0]["evidence"])
        if checks[0].get("screen"):
            info["yielded"] = sum(row["screen"] != "NOT_YIELDED" for row in checks)
    return checks, flags, states


def build(root, out):
    """Scan saved run directories. No change to analysis inputs or recorders.
    [REF docs/source/components/nbc105/chs457_history.py.md]
    """
    root = Path(root).resolve()
    out = Path(out).resolve()
    require(
        root.name == "Common480_SHS350x16_R84x15_P28" and not out.is_relative_to(root),
        "separate R84 destination",
    )
    groups = {"Runs": [], "Hinges": [], "Flags": [], "Damage": []}
    for path in sorted(manifests(root.parent)):
        ident = {
            "study": path.parents[4].name,
            "layout": path.parents[3].name,
            "run": path.parent.name,
        }
        info = {
            **ident,
            "current_R84": path.parents[4] == root,
            "status": "UNVERIFIED",
            "issue": "",
        }
        groups["Runs"].append(info)
        try:
            for key, items in zip(
                ("Hinges", "Flags", "Damage"), _review(path, root, info), strict=True
            ):
                groups[key].extend(
                    {
                        **ident,
                        "status": info["status"],
                        "event": info["event"],
                        "current_R84": info["current_R84"],
                        **row,
                    }
                    for row in items
                )
        except (
            ValueError,
            IndexError,
            KeyError,
            TypeError,
            OSError,
            RuntimeError,
            StopIteration,
        ) as exc:
            info.update(issue=type(exc).__name__)
            if (
                isinstance(exc, ValueError)
                and len(str(exc)) < 56
                and all(v not in str(exc) for v in (":", "/", "\\"))
            ):
                info["issue"] += " " + str(exc)
    groups["Layouts"] = []
    for name in NAMES:
        records = [r for r in groups["Runs"] if r["layout"] == name]
        current = [r for r in records if r["current_R84"]]
        counts = Counter(r["status"] for r in current if not r["issue"])
        groups["Layouts"].append(
            {
                "layout": name,
                "R84_attempts": len(current),
                "R84_windows": counts["WINDOW"],
                "R84_full": counts["FULL"],
                "R84_no_receipt": counts["NO_COMPLETION"],
                "R84_issues": sum(bool(r["issue"]) for r in current),
                "archive_hinge_tables": sum(
                    "peak_beam" in r and not r["current_R84"] for r in records
                ),
            }
        )
    out.mkdir(parents=True, exist_ok=True)
    for key, items in groups.items():
        export(out, key, items, ("layout",))
    return groups


if __name__ == "__main__":
    import sys

    data = build(*sys.argv[1:])
    print({k: len(v) for k, v in data.items()})
    print(Counter(row["issue"] for row in data["Runs"]))
