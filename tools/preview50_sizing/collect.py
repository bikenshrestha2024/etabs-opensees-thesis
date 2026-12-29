"""Join signed, versioned measurement sets, without blending force bases.

[REF tools/preview50_sizing/README.md]
"""

import argparse
import hashlib
import json
import math
import shutil
import zipfile
from pathlib import Path

if __package__:
    from .replay import REPORTS, ROOT, TRIALS, read, require, save, sha
else:
    from replay import REPORTS, ROOT, TRIALS, read, require, save, sha

LAYOUTS = ("M5", "M0", "M1", "M6", "M2", "M3", "M4")


def unique(rows, keys):
    require(
        len(rows) == len({tuple(x[k] for k in keys.split()) for x in rows}),
        "Duplicate record: " + keys,
    )


def checked(folder, name):
    index = read(folder / "Done.csv")
    path = folder / (name + ".csv")
    matches = [r for r in index if r["file"] == path.name]
    if not matches and name == "Flags" and not path.exists():
        return []
    require(
        len(matches) == 1 and matches[0]["sha256"] == sha(path),
        "Damaged replay " + name,
    )
    return read(path)


def consume(folders, layout, model):
    tables = {k: [] for k in ("Peaks", "Checks", "Flags", "Schedule")}
    evidence = None
    for folder in folders:
        current = checked(folder, "Inputs")
        unique(current, "combination")
        require(
            len(current) == 49
            and all(
                r["layout"] == layout and r["model_sha256"] == model for r in current
            ),
            "Mixed layout or force basis",
        )
        require(evidence is None or evidence == current, "Input changed between trials")
        evidence = current
        for table, entries in tables.items():
            rows = checked(folder, table)
            require(all(x["layout"] == layout for x in rows), "Wrong trial layout")
            entries.extend(rows)
    unique(tables["Peaks"], "trial method member check")
    unique(tables["Checks"], "trial member check")
    unique(tables["Schedule"], "trial beam zone")
    for table in ("Peaks", "Checks"):
        require({r["trial"] for r in tables[table]} == set(TRIALS), "Missing trials")
    return dict(tables, Inputs=evidence)


def _check_names(rows, chs):
    expected = {
        "Flexure and torsion",
        "Shear and torsion stress",
        "Links",
        "Outer legs",
        "Link spacing",
        "P-M-M",
        "Governing strength",
        "Supplementary torsion",
        "SCWB required / available",
        "Joint links",
    }
    if chs > 0:
        expected.update(("Axial strength", "Apex mechanism"))
    require(
        len(rows) == len(expected) and {r["check"] for r in rows} == expected,
        "Checks differ from active CHS inventory",
    )


def collect(st, dest, source, bound=None):
    require(not dest.exists(), "Use a fresh report directory")
    manifest = st / "Queue/HeldManifest.json"
    jobs = json.loads(manifest.read_bytes())["jobs"]
    unique(jobs, "id")
    require(len(jobs) == 14 and jobs[0]["id"] == "M5_Gorkha_XY_ULS_1", "Queue manifest")
    ifcs = read(source / "IFC.csv")
    unique(ifcs, "profile layout")
    ids = {(r["profile"], r["layout"]): r["model_sha256"] for r in ifcs}
    require(len(ids) == 21, "IFC profile inventory")
    with zipfile.ZipFile(
        ROOT / "docs/validation/20261229_TAPER28/RevitIFC.zip"
    ) as archive:
        for r in ifcs:
            require(
                hashlib.sha256(archive.read(r["file"])).hexdigest() == r["sha256"],
                "IFC file mismatch",
            )
    for j in jobs:
        key = ("Preview50", j["layout"])
        require(ids[key] in ("", j["model_sha256"]), "Model mismatch")
        ids[key] = j["model_sha256"]
    overlay_files = read(st / "IFC" / "IFC.csv")
    unique(overlay_files, "layout")
    require(
        {r["layout"] for r in overlay_files} == set(LAYOUTS), "Trial F IFC inventory"
    )
    for x in overlay_files:
        m = x["layout"]
        require(
            sha(st / "IFC" / x["file"]) == x["sha256"] and int(x["receivers"]) == 56,
            "IFC trial identity",
        )
        ids["TrialF", m] = ids[
            "Preview50", m
        ]  # parent force identity, never a reanalysis ID
        ifcs.append(
            {
                "profile": "TrialF",
                "layout": m,
                "file": x["file"],
                "objects": x["objects"],
                "chs": x["chs"],
                "fvd": x["fvd"],
                "piers": x["plates"],
                "steel_m3": "",
                "model_sha256": ids["Preview50", m],
                "sha256": x["sha256"],
                "scope": "Geometry only. Model digest identifies parent actions.",
            }
        )
    data = []

    def add(model, m, method, member, check, status, val, where, src, note):
        require(
            status in {"WITHIN", "OVER", "REVIEW", "NO DATA", "N/A", "HOLD"},
            "Unknown status",
        )
        require(
            val == "" or (math.isfinite(float(val)) and float(val) >= 0),
            "Invalid ratio",
        )
        require(
            status not in ("WITHIN", "OVER")
            or (
                val != ""
                and (float(val) <= 1 if status == "WITHIN" else float(val) >= 1)
            ),
            "Bad check",
        )
        data.append(
            {
                "model": model,
                "layout": m,
                "method": method,
                "member": member,
                "check": check,
                "status": status,
                "ratio": val,
                "location": where,
                "source": src,
                "action": note,
                "model_sha256": ids[model, m],
            }
        )

    checks = read(source / "ReviewChecks.csv")
    unique(checks, "layout method member check run key object storey")
    require(
        not any(x["ratio"].startswith("2.69147") for x in checks), "Obsolete reference"
    )
    for n, x in enumerate(checks, 2):
        m = x["layout"]
        require(ids["P36", m] == x["model_sha256"], "Mismatch in P36 checks")
        loc = " ".join(
            filter(
                None,
                (
                    x["earthquake"],
                    x["direction"],
                    ("part " + x["part"]) if x["part"] else "",
                    ("floor " + x["storey"]) if x["storey"] else "",
                    x["object"],
                ),
            )
        )
        add(
            "P36",
            m,
            x["method"],
            x["member"],
            x["check"],
            x["status"],
            x["ratio"],
            loc,
            source.name + "/ReviewChecks.csv #" + str(n),
            x["role"] + " | " + (x["remark"] or x["basis"]),
        )
    for n, x in enumerate(read(source / "Methods.csv"), 2):
        m = x["layout"]
        require(ids["Taper17", m] == x["model_sha256"], "Mismatch in Taper17")
        member = {
            "CHS": "Brace",
            "RC": "Shear wall",
            "Coupling": "Coupling beam",
            "Taper17": "Steel plate",
        }.get(x["group"].split()[0], x["group"].split()[0])
        status = {
            "Within reference": "WITHIN",
            "Above reference": "REVIEW",
            "Within screen": "WITHIN",
            "Over screen": "OVER",
        }[x["status"]]
        add(
            "Taper17",
            m,
            x["method"].replace("_", " "),
            member,
            x["group"],
            status,
            x["peak_use"],
            x["critical"] + " " + x["case"],
            source.name + "/Methods.csv #" + str(n),
            x["basis"] + " | " + x["status"],
        )
    tables = {name: [] for name in ("Peaks", "Checks", "Inputs", "Flags")}
    summary = []
    overlay = []
    readiness = []
    for m in LAYOUTS:
        digest = ids["Preview50", m]
        add(
            "Preview50",
            m,
            "Identity",
            "Frame",
            "Original elastic geometry",
            "HOLD",
            "",
            "",
            "Queue.csv",
            "Force model for the Trial F comparison. No revised stiffness or mass.",
        )
        folders = [
            z / m
            for z in (st / "Replay", st / "Revised")
            if (z / m / "Done.csv").is_file()
        ]
        if bound and m == "M2" and (bound / "M2Forces/M2/Done.csv").is_file():
            require(not folders, "Duplicate M2 replay")
            folders = [bound / "M2Forces/M2"]
        if folders:
            batch = consume(folders, m, digest)
            for name, entries in tables.items():
                entries.extend(batch[name])
            trial = [
                {k: v for k, v in x.items() if k != "layout"}
                for x in batch["Schedule"]
                if x["trial"] == "F"
            ]
            require(
                len(trial) == 184 and (not overlay or trial == overlay),
                "Trial F must use one common schedule",
            )
            overlay = trial
            for id_ in TRIALS:
                a = [x for x in batch["Checks"] if x["trial"] == id_]
                by = {x["check"]: float(x["ratio"]) for x in a}
                _check_names(a, int(next(j["chs"] for j in jobs if j["layout"] == m)))
                count = sum(int(x["above"]) for x in a)
                require(
                    len([x for x in batch["Flags"] if x["trial"] == id_]) == count,
                    "Flag coverage",
                )
                summary.append(
                    {
                        "layout": m,
                        "trial": id_,
                        "flags": count,
                        "flexure": by["Flexure and torsion"],
                        "mechanism": by.get("Apex mechanism", ""),
                        "stress": by["Shear and torsion stress"],
                        "links": by["Links"],
                        "column": by["Governing strength"],
                        "min_SCWB": 1.2 / by["SCWB required / available"],
                        "brace": by.get("Axial strength", ""),
                        "result": "OVER" if count else "WITHIN SCREEN",
                    }
                )
            for name in ("Peaks", "Checks"):
                for r in batch[name]:
                    if r["trial"] not in ("Cage17", "F"):
                        continue
                    role = r.get("method", "All actions")
                    status = (
                        "WITHIN"
                        if int(r["above"]) == 0
                        else ("REVIEW" if "SLS" in role or "ESM" in role else "OVER")
                    )
                    check = r["trial"] + " | " + r["check"]
                    add(
                        "TrialF" if r["trial"] == "F" else "Preview50",
                        m,
                        role,
                        r["member"],
                        check,
                        status,
                        r["ratio"],
                        r["location"],
                        name + ".csv | " + r.get("case", role),
                        "Fixed forces only. "
                        + r["above"]
                        + " of "
                        + r["count"]
                        + " above criterion. Rebuild before adoption.",
                    )
        else:
            for member in ("Beam", "Column", "Joint", "Brace"):
                add(
                    "TrialF",
                    m,
                    "Replay",
                    member,
                    "Trial F",
                    "NO DATA",
                    "",
                    "",
                    "Queue.csv",
                    "Await both complete force sets.",
                )
        for member, reason in [
            (
                "Beam",
                "Rebuild mass, stiffness and links. Detail anchorage and the apex load path.",
            ),
            (
                "Column",
                "Recheck confinement and P-M-M with revised axial forces and joint hierarchy.",
            ),
            (
                "Shear wall",
                "Confirm signed concrete and connection transfer, boundary strains and anchorage.",
            ),
            (
                "Steel plate",
                "Verify thickness grade, buckling, welds and synchronized N-M-V at every cut.",
            ),
            (
                "Coupling beam",
                "Recover signed shears, check diagonal bars, confinement and anchorage.",
            ),
            ("Brace", "Verify gusset, rotation, buckling and collector transfer."),
            ("FVD", "Check stroke, velocity, energy, anchors and device test limits."),
        ]:
            field = {"Brace": "chs", "FVD": "fvd"}.get(member)
            absent = field and not int(next(j[field] for j in jobs if j["layout"] == m))
            add(
                "TrialF",
                m,
                "NLTHA",
                member,
                "Trial F acceptance",
                "N/A" if absent else "HOLD",
                "",
                "",
                "Queue.csv",
                "Absent in this layout" if absent else reason,
            )
        add(
            "TrialF",
            m,
            "Frame 25%",
            "Frame",
            "Trial F independent resistance",
            "HOLD",
            "",
            "",
            "Queue.csv",
            "Rebuild the independent frame and check both axes including second-order effects.",
        )
        readiness.append(
            {
                "layout": m,
                "model_sha256": digest,
                "replay": "DONE" if folders else "WAITING",
                "trial_F": summary[-1]["result"] if folders else "NO DATA",
                "rebuilt": "NO",
                "nonlinear": "HELD",
                "decision": "HOLD",
                "next_action": (
                    "Rework flagged locations"
                    if int(summary[-1]["flags"])
                    else "Rebuild under new identity"
                )
                if folders
                else "Complete elastic actions",
            }
        )
    require(overlay, "No checked layouts")
    dest.mkdir(parents=True)
    save(dest / "TrialF.csv", overlay)
    shutil.copyfile(st / "IFC" / "BeamMap.csv", dest / "RevitMapping.csv")
    if bound:
        bound_jobs = read(bound / "Matched/MatchedJobs.csv")
        unique(bound_jobs, "job")
        require(
            [r["job"] for r in bound_jobs] == ["F_" + j["id"] for j in jobs],
            "Mismatched trial order",
        )
        for row in readiness:
            name = row["layout"]
            path = bound / "TrialF/Build" / f"Built{name}.json"
            target = json.loads(path.read_bytes())
            require(
                target["layout"] == name
                and target["parent"] == row["model_sha256"]
                and target["trial_sha256"] == sha(dest / "TrialF.csv"),
                "Wrong target",
            )
            for job in bound_jobs:
                if not job["job"].startswith("F_" + name + "_"):
                    continue
                require(
                    job["status"] == "HELD"
                    and job["build_sha256"] == sha(path)
                    and job["target_sha256"] == target["model_sha256"]
                    and job["config_sha256"] == target["config"],
                    "Changed build",
                )
            row.update(
                rebuilt="ASSEMBLED",
                target_sha256=target["model_sha256"],
                next_action="Reanalyse new stiffness and mass. Review joints and transfer."
                if row["replay"] == "DONE"
                else "Await Preview50 forces and verify changed model.",
            )
        for row in data:
            if row["model"] in ("TrialF", "Preview50"):
                row["action"] = (
                    row["action"]
                    .replace("Rebuild before adoption.", "Reanalyse before adoption.")
                    .replace(
                        "Rebuild mass, stiffness and links.",
                        "Check revised demand and links.",
                    )
                )
    for name, rows in dict(
        tables, Summary=summary, Queue=readiness, Sizing=data, IFC=ifcs
    ).items():
        save(dest / (name + ".csv"), rows)
    plan = [
        {
            "priority": i,
            "job": "F_" + r["id"],
            "parent": r["model_sha256"],
            "target_sha256": "",
            "baseline": r["baseline_run"],
            "recorders": r["baseline_plate_channels"],
            "trial_sha256": sha(dest / "TrialF.csv"),
            "manifest_sha256": sha(manifest),
            "status": "HELD",
            "reason": "Requires new model, matched independent checks and validated runner",
        }
        for i, r in enumerate(jobs, 1)
    ]
    save(dest / "MatchedJobs.csv", bound_jobs if bound else plan)
    print(len(data), "sizing rows,", len(summary), "trial results,", len(plan), "held")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("study", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--evidence", type=Path, default=REPORTS / "REVIEW_30")
    p.add_argument("--bound-study", type=Path)
    args = p.parse_args()
    collect(args.study, args.destination, args.evidence, args.bound_study)
