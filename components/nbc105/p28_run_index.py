"""Read-only inventory of local damped outrigger trials and P28 material states.
[REF docs/validation/P28_DETAIL.md]
"""

import json
import os
from collections import Counter
from math import isclose, isfinite
from pathlib import Path

from components.nbc105 import p28_history as history
from components.nbc105.p28_linear import require, rows, save, sha256_file
from components.ui.opensees_studio_case import load_case
from components.validation import report_folder as reports


def manifests(outputs):
    # Model-owned runs plus the local pier studies. Exclude pytest and copied workbooks.
    """Yield the input records of all saved runs. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    for pat in ("*/M[0-6]/", "*/*/M[0-6]/"):
        yield from sorted(
            outputs.glob(pat + Path(reports.NONLINEAR).as_posix() + "/*/Inputs.json")
        )


def extras(outputs):
    # Loose exports, continuation trials and archived snapshots are never promoted.
    """Older study folders beside the outputs. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    for root in [
        *outputs.parent.glob("NLTHA_*"),
        *outputs.glob("Common480*"),
        outputs / "StepCost",
    ]:
        if not root.is_dir():
            continue
        for d, subs, files in os.walk(root):
            subs[:] = [
                s
                for s in subs
                if s
                not in (
                    "DAMPED_OUTRIGGER",
                    "REPORTS",
                    "OpenSees_Python",
                    "09_SOFTWARE_DIAGNOSTICS",
                    "01_ETABS_EXPORT",
                    "03_ESM",
                    "05_MRSM",
                )
            ]
            if "Case_Summary.json" in files:
                yield Path(d) / "Case_Summary.json"


def read(f):
    """Read a JSON file. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    return json.loads(f.read_bytes())


def classify(folder, card):
    """State of a run folder and its completion record. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    plan = card["plan"]
    if not (folder / "Completed.json").exists():
        return "NO_COMPLETION", {}
    finish = read(folder / "Completed.json")
    if plan["level"] != "NONLINEAR_RC":
        return "ELASTIC_" + str(finish.get("status", "UNKNOWN")), {}
    require(finish["status"] == "NONLINEAR_RC_PROCESS_FINISHED", "solver receipt")
    case = folder / "NONLINEAR_RC" / plan["orientation"]
    s = read(case / "Case_Summary.json")
    require(
        finish["summary"]["cases"] == [s]
        and s["model_sha256"] == card["model_sha256"] == finish["model_sha256"]
        and plan["event"] == s["pair_id"]
        and plan["orientation"] == s["orientation"]
        and plan["limit_state"] == s["limit_state"],
        "mixed records",
    )
    gate = s["completion_gate"]
    require(
        gate == read(case / "Accepted_History_Completion_Gate.json"),
        "different completion gate",
    )
    if "record_start_s" not in s:
        if (
            gate.get("full_record_completed")
            and s["status"] == "COMPLETED_EXPLORATORY_RECORD"
        ):
            return "LEGACY_FULL_GATE", s
        return "LEGACY_START_UNKNOWN", s
    return history.duration_class(gate, s["record_start_s"], s["status"]), s


def state_channels(folder, info):
    """Join member states and material states of one run. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    data = folder / "NONLINEAR_RC" / info["orientation"]
    rec = rows(data / "Member_States.csv")
    mat = rows(data / "Material_States.csv")
    frames = rows(data / "Concurrent_Final_Frame_Actions.csv")

    def ids(group):
        return {(r["element"], r["member"], r["category"]) for r in group}

    require(
        len(rec) == len(mat) == len(ids(rec)) == len({r["element"] for r in rec})
        and ids(mat) == ids(rec),
        "mixed material and member tags",
    )
    covered = []
    for family, n in (("BEAM", 3300), ("COLUMN", 450), ("WALL", 3200)):
        group = [r for r in mat if r["category"] == family]
        require(len(group) == n, "missing material response")
        for ch in (
            "core_compression_strain",
            "cover_compression_strain",
            "steel_tension_strain",
            "steel_compression_strain",
        ):
            active = [r for r in group if r[ch] != ""]
            require(
                active
                and (
                    len(active) == n
                    or (
                        family == "WALL"
                        and ch.startswith(("core_", "cover_"))
                        and all(
                            bool(r["core_compression_strain"])
                            != bool(r["cover_compression_strain"])
                            for r in group
                        )
                    )
                )
                and all(isfinite(float(r[ch])) for r in active),
                "invalid recorded strain",
            )
            top = max(active, key=lambda r: abs(float(r[ch])))
            covered.append(
                (family, ch, top["element"], top["member"], top[ch], len(active))
            )
    keys = {(r["element_tag"], r["end"]) for r in frames}
    tags = {r["element_tag"] for r in frames}
    require(
        len(keys) == len(frames) == 2 * len(tags)
        and keys == {(t, e) for t in tags for e in ("I", "J")}
        and all(
            isclose(float(r["time_s"]), info["achieved_s"], abs_tol=1.0e-7)
            for r in frames
        ),
        "mixed frame ends",
    )
    for ch in ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm"):
        require(all(isfinite(float(r[ch])) for r in frames), "invalid end action")
        top = max(frames, key=lambda r: abs(float(r[ch])))
        covered.append(
            (
                "FINAL_FRAME_" + top["end"],
                ch,
                top["element_tag"],
                "",
                top[ch],
                len(frames),
            )
        )
    # These are hinge records, not concrete fibre strains.
    coupling = rows(data / "Coupling_Beam_Checks.csv")
    require(
        len(coupling) == len({r["beam"] for r in coupling}) == 100
        and all(
            isfinite(float(r[k]))
            for r in coupling
            for k in (
                "hinge_rotation_rad",
                "shear_ratio",
                "strength_loss_rad",
                "plateau_rad",
            )
        )
        and all(
            float(r["strength_loss_rad"]) > 0 and float(r["plateau_rad"]) > 0
            for r in coupling
        ),
        "invalid coupling hinge inputs",
    )
    counts = []
    for family in ("BEAM", "COLUMN", "WALL"):
        group = [r for r in mat if r["category"] == family]
        counts.append(
            {
                "family": family,
                "segments": len(group),
                "core_samples": sum(r["core_compression_strain"] != "" for r in group),
                "cover_samples": sum(
                    r["cover_compression_strain"] != "" for r in group
                ),
                **{
                    label: sum(r[label + "_s"] != "" for r in group)
                    for label in (
                        "CRACKED",
                        "COVER_AT_STRENGTH",
                        "STEEL_YIELDED",
                        "COVER_LOST",
                        "CORE_AT_STRENGTH",
                        "CORE_CRUSHED",
                    )
                },
            }
        )
    return covered, counts, coupling


def build(root, out):
    """Write the inventory of the saved earthquake runs. [REF docs/source/components/nbc105/p28_run_index.py.md]"""
    root, out = Path(root), Path(out)
    inputs = sorted(manifests(root.parent))
    attempts = []
    peaks = []
    checks = []
    states = []
    materials = []
    hinges = []
    loose = []
    cases = {}
    from components.nbc105.p28_joint_report import page

    verified = page(load_case(root / "M0"))
    require(verified, "baseline report missing")
    trial = rows(verified.parent / "Bars/Beams.csv")
    reserve = rows(out.parent / "Beam/Reserve_Beams.csv")
    for path in inputs:
        folder = path.parent
        layout = folder.parents[2]
        group = layout.parent
        study = group.relative_to(root.parent).as_posix()
        item = {
            "series": study,
            "layout": layout.name,
            "run": folder.name,
            "level": "",
            "event": "",
            "orientation": "",
            "state": "",
            "classification": "UNVERIFIED",
            "record_start_s": "",
            "achieved_s": "",
            "duration_s": "",
            "peak_X_pct": "",
            "peak_Y_pct": "",
            "energy": "",
            "beam_core": "",
            "column_core": "",
            "model": "",
            "receipt": "",
            "issue": "",
        }
        attempts.append(item)
        try:
            card = read(path)
            p = card["plan"]
            require(card["layout"] == layout.name, "layout")
            item.update(
                level=p["level"],
                event=p["event"],
                orientation=p["orientation"],
                state=p["limit_state"],
                model=card["model_sha256"],
                beam_core=p.get("beam_core", ""),
                column_core=p.get("column_core", ""),
            )
            status, s = classify(folder, card)
            item["classification"] = status
            if status != "NO_COMPLETION":
                item["receipt"] = sha256_file(folder / "Completed.json")
            if not s:
                continue
            item.update(
                record_start_s=s.get("record_start_s", ""),
                achieved_s=s["completion_gate"]["achieved_time_s"],
                duration_s=s["completion_gate"]["full_record_duration_s"],
                peak_X_pct=100 * float(s["max_story_drift_X"]),
                peak_Y_pct=100 * float(s["max_story_drift_Y"]),
                energy=s["energy_balance_status"],
            )
            if not group.name.startswith(root.name):
                continue
            if layout not in cases:
                cases[layout] = load_case(layout)
            case = cases[layout]
            require(
                case.model_sha256 == card["model_sha256"]
                and case.config_sha256 == card["config_sha256"],
                "different layout version",
            )
            identity = {
                "series": study,
                "run": folder.name,
                "layout": layout.name,
                "event": p["event"],
                "orientation": p["orientation"],
            }
            info = identity.copy()
            top, _, _, _ = history.review(folder, case, info)
            recorded, events, coupling = state_channels(folder, info)
            bars = read(folder / "Reinforcement_Design.json")["beams"]
            mapping = {}
            for x in bars:
                mapping.setdefault((str(x["beam"]), x["zone"]), []).append(x)
            require(
                set(mapping) == {(r["beam"], r["zone"]) for r in reserve}
                and len(mapping) == len(reserve) == 1750,
                "incomplete beam design",
            )

            # Apex splits middle spans. Compare all subzones, never overwrite one side.
            def changed(r, previous, mapping=mapping):
                prefix = "trial_" if previous else ""
                return any(
                    any(
                        json.loads(r[prefix + k]) != list(d[k])
                        for k in ("top", "bottom")
                    )
                    or any(
                        float(r[prefix + (v if previous else k)])
                        != float(d["hoops"][v])
                        for k, v in (
                            ("legs", "legs"),
                            ("db_mm", "hoop_mm"),
                            ("pitch_mm", "spacing_mm"),
                        )
                    )
                    for d in mapping[r["beam"], r["zone"]]
                )

            info["different_beam_zones"] = sum(changed(r, True) for r in trial)
            info["reserve_changes"] = sum(changed(r, False) for r in reserve)
            info["extra_rows"] = len(bars) - len(mapping)
            info["retained_geometry"] = group == root
            info["acceptance"] = "OPEN"
            checks.append(info)
            materials.extend({**identity, **r} for r in events)
            hinges.extend(
                {
                    **identity,
                    **r,
                    "rotation_to_plateau": abs(float(r["hinge_rotation_rad"]))
                    / float(r["plateau_rad"]),
                    "rotation_to_loss": abs(float(r["hinge_rotation_rad"]))
                    / float(r["strength_loss_rad"]),
                }
                for r in coupling
            )
            for r in top:
                peaks.append({**identity, **r})
            for family, ch, tag, member, val, n in recorded:
                states.append(
                    {
                        **identity,
                        "family": family,
                        "channel": ch,
                        "element": tag,
                        "member": member,
                        "value": val,
                        "sample_rows": n,
                    }
                )
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OSError,
            RuntimeError,
        ) as exc:
            item["issue"] = type(exc).__name__ + (
                " " + str(exc) if isinstance(exc, KeyError) else ""
            )
            item["classification"] = "UNVERIFIED"
    for path in sorted(extras(root.parent)):
        try:
            s = read(path)
            loose.append(
                {
                    "archive": path.relative_to(root.parent.parent).parts[0],
                    "summary": sha256_file(path),
                    "model": s.get("model_sha256", ""),
                    "event": s.get("pair_id", ""),
                    "orientation": s.get("orientation", ""),
                    "reported": s.get("status", ""),
                    "classification": "STANDALONE SUMMARY ONLY",
                }
            )
        except (OSError, ValueError):
            raise ValueError("unreadable archive summary") from None
    for k, group in (
        ("Inventory", attempts),
        ("Completed", checks),
        ("Peaks", peaks),
        ("Channels", states),
        ("MaterialEvents", materials),
        ("Coupling", hinges),
        ("Archive", loose),
    ):
        if group:
            save(out / (k + ".csv"), group)
    counts = Counter((r["series"], r["level"], r["classification"]) for r in attempts)
    save(
        out / "Counts.csv",
        [
            {"series": k[0], "level": k[1], "class": k[2], "runs": v}
            for k, v in sorted(counts.items())
        ],
    )
    return len(attempts), len(checks), len(loose)
