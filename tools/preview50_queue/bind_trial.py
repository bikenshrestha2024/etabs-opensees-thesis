"""Bind Review 32 jobs to separately built Trial F cases. Never dispatch.

Run build once, then verify or check [--job F_M5_Gorkha_XY_ULS_1].
The output folder is created only after all 14 identities have matched.
[REF tools/preview50_queue/README.md]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

if __package__:
    from . import stage
else:
    import stage

    # Direct script invocation must use this checkout's receipt readers.
    sys.path.insert(0, str(stage.REPO))


ROOT = stage.OUT / "Study33/TrialF"
DEST = stage.OUT / "Study33/Matched"
REVIEW = stage.REPO / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_32"
HELD = stage.REPO / "docs/validation/20261229_REVIEW32/HeldManifest.json"
HELD_SHA = "18605f16137916f5cba46206db391e5f58ab3c1ff401e67714b79b88d55828ac"
TRIAL_SHA = "8da904197645ae37077e0fbf62a2423974e19665e0655e5b10662f949a4ec6cf"
JOBS_SHA = "e587dfb0be0a8ba6590815a7f328cb4170e43239d40e5a10eade6bf26136e763"
_check = stage._check


def _schedule():
    path = REVIEW / "TrialF.csv"
    _check(stage._sha(path) == TRIAL_SHA, "Trial F schedule changed")
    rows = stage._rows(path)
    sizes = {}
    for row in rows:
        size = float(row["b_mm"]), float(row["h_mm"])
        _check(
            row["trial"] == "F" and sizes.setdefault(row["beam"], size) == size,
            "Inconsistent beam zone geometry",
        )
    _check(
        len({(r["beam"], r["zone"]) for r in rows}) == len(rows) == 184
        and len(sizes) == 66,
        "Trial F changed zones",
    )
    return sizes


def _match(rows, jobs):
    _check(len(rows) == len(jobs) == 14, "Expected 14 pairs")
    for priority, (row, job, (layout, event)) in enumerate(
        zip(rows, jobs, stage.ORDER, strict=True), 1
    ):
        key = f"{layout}_{event.replace(' ', '-')}_XY_ULS_1"
        _check(
            row["priority"] == str(priority)
            and job["layout"] == layout
            and job["id"] == key
            and row["job"] == "F_" + key
            and row["parent"] == job["model_sha256"]
            and row["target_sha256"] == ""
            and row["baseline"] == job["baseline_run"]
            and row["recorders"] == str(job["baseline_plate_channels"])
            and row["manifest_sha256"] == HELD_SHA
            and row["trial_sha256"] == TRIAL_SHA
            and row["status"] == job["state"] == "HELD",
            f"Invalid Review 32 row {priority}",
        )


def _sources():
    jobs = REVIEW / "MatchedJobs.csv"
    _check(
        stage._sha(jobs) == JOBS_SHA
        and stage._sha(HELD) == stage._sha(stage.FILE) == HELD_SHA,
        "Review 32 inputs changed",
    )
    # This also checks the P36 native inputs, waveforms, completed windows and recorder gaps.
    manifest = stage._manifest()
    stage._verify(HELD, manifest)
    rows = stage._rows(jobs)
    _match(rows, manifest["jobs"])
    return rows, manifest


def _dimensions(parent, cfg, changes):
    for key, index in (("beam_widths_mm", 0), ("beam_depths_mm", 1)):
        expected = dict(parent[key])
        expected.update({beam: size[index] for beam, size in changes.items()})
        _check(len(expected) == 750 and cfg[key] == expected, f"Inconsistent {key}")


def _geometry(path, cfg, config_hash, devices, pairs):
    # The exported nodes and frames precede the much larger shell and load tables.
    # Bound memory even if a newer exporter changes field order. Reject unsupported formats.
    with path.open("rb") as stream:
        header, sep, _ = stream.read(8 * 2**20).partition(b'  "shells": [')
    _check(bool(sep), "Unrecognized Trial F export format")
    data = json.loads(header + b'"shells":[]}')
    _check(data["config_sha256"] == config_hash, "Model does not reference its config")
    nodes = data["nodes"]
    hosts = set()
    legs = Counter(("FVD", int(d["node_i"]), int(d["node_j"])) for d in devices)
    beams, ends, columns = set(), defaultdict(list), set()
    for frame in data["frames"]:
        tag, kind, p = frame["object"], frame["category"], frame["properties"]
        if kind == "BEAM":
            beams.add(tag)
            for node in frame["nodes"]:
                ends[node].append(tag)
            width, depth = (
                cfg["beam_widths_mm"][tag] / 1000,
                cfg["beam_depths_mm"][tag] / 1000,
            )
            _check(
                math.isclose(frame["physical_width_m"], width)
                and math.isclose(frame["physical_depth_m"], depth)
                and math.isclose(p["A"], width * depth),
                f"Wrong beam geometry {tag}",
            )
        elif kind == "COLUMN":
            _check(
                frame["physical_width_m"] == frame["physical_depth_m"] == 1.3,
                "Unexpected column",
            )
            columns.add(tag)
        elif kind == "BRACE":
            if "round_m" not in p:
                hosts.add(tag)
                continue
            _check(
                p["round_m"] == [0.4064, 0.02]
                and p["E"] == 200000000
                and p["chs_basis"] == "CHS_IS800_PIN_V1"
                and frame["release_i"]
                and frame["release_j"]
                and math.isclose(frame["length"], math.hypot(3, 3.8)),
                "Unexpected CHS leg",
            )
            lower, apex = sorted(frame["nodes"], key=lambda n: nodes[str(n)][2])
            legs["CHS", lower, apex] += 1
    _check(
        len(beams) == 750
        and len(columns) == 450
        and hosts == {x["source_frame"] for x in devices}
        and len(hosts) == len(devices),
        "Incomplete beams or replacement hosts",
    )
    intended = Counter()
    for row in pairs:
        i, j, apex = (int(row[key]) for key in ("lower_i", "lower_j", "apex"))
        a, b, c = (nodes[str(n)] for n in (i, j, apex))
        _check(
            math.isclose(math.dist(a, b), 6)
            and math.isclose(a[2], b[2])
            and math.isclose(c[2] - a[2], 3.8)
            and len(ends[apex]) == 2
            and len(set(ends[apex])) == 1
            and all(
                math.isclose((a[k] + b[k]) / 2, c[k], abs_tol=1.0e-6) for k in (0, 1)
            ),
            "Inverted V leg does not meet the receiving beam midpoint",
        )
        for lower in (i, j):
            intended[row["kind"], lower, apex] += 1
    _check(
        legs == intended and all(n == 1 for n in legs.values()),
        "Leg assignment mismatch",
    )
    return Counter(f["object"] for f in data["frames"] if f["category"] == "BEAM")


def _loads(parent, built):
    # The beam section revision changes dead weight only. Keep gravity, capacity and
    # seismic weights separate even though their increments should agree.
    delta = built["net_change_kN"]
    _check(
        delta > 0
        and built["live_kN"] == parent["live_kN"]
        and all(
            math.isclose(built[k] - parent[k], delta, abs_tol=1.0e-5)
            for k in (
                "dead_kN",
                "full_D_L_kN",
                "active_Table5_kN",
                "capacity_D_halfL_kN",
            )
        ),
        "Trial F self-weight change is inconsistent across load ledgers",
    )


def _target(source, changes):
    name = source["layout"]
    case = ROOT / "Cases" / name
    receipt = ROOT / "Build" / f"Built{name}.json"
    built = stage._read(receipt)
    model, config = stage._sha(case / stage.MODEL), stage._sha(case / stage.CONFIG)
    cfg = stage._read(case / stage.CONFIG)
    scope = cfg["member_scope"]
    _check(
        model == built["model_sha256"]
        and built["status"] == "ASSEMBLED_ONLY"
        and model not in (source["model_sha256"], source["parent_sha256"])
        and config == built["config"]
        and config != source["config_sha256"]
        and name
        == built["layout"]
        == scope["layout"]
        == cfg["outrigger_layout"]["variant"]
        and scope["study"] == "TrialF"
        and built["parent"] == scope["parent"] == source["model_sha256"]
        and built["trial_sha256"] == scope["trial_sha256"] == TRIAL_SHA,
        f"{name} target, parent or schedule mismatch",
    )
    old = stage._read(stage.TRIAL / "Cases" / name / stage.CONFIG)
    _dimensions(old, cfg, changes)
    _loads(stage._read(stage.TRIAL / "Build" / receipt.name), built)
    _check(
        cfg["storey_heights_mm"] == stage.HEIGHTS
        and cfg["roof_trial"]["reinforcement_trial_MPa"] == 550
        and all(
            cfg["core_trial"][k] == old["core_trial"][k]
            for k in (
                "plate_schedule_mm",
                "plate_by_object_mm",
                "steel_round_mm",
                "chs_basis",
            )
        )
        and built["plated_piers"] == 225
        and built["CHS"] == source["chs"]
        and built["FVD"] == source["fvd"],
        f"{name} scope mismatch",
    )
    pairs = ROOT / "Build" / f"Pairs{name}.csv"
    table = stage._rows(pairs) if name != "M0" else []
    pair_sha = stage._sha(pairs) if table else None
    _check(
        pair_sha == source["pairs_sha256"] and len(table) == built["pairs"],
        f"{name} CHS/FVD pair list changed",
    )
    devices, nominated = [], None
    if built["FVD"]:
        review = "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
        path = case / review / model / "Inverted_V_Review.json"
        target = stage._read(path)
        parent = stage._read(
            stage.TRIAL / "Cases" / name / review / source["model_sha256"] / path.name
        )
        devices, nominated = target["proposed"], stage._sha(path)
        _check(
            target["identity"]["model_sha256"] == model
            and target["identity"]["config_sha256"] == config
            and target["layout"] == name
            and devices == parent["proposed"]
            and target["selected"] == parent["selected"]
            and target["grid"] == []
            and target["active"] is False,
            f"{name} FVD nomination mismatch",
        )
    counts = _geometry(case / stage.MODEL, cfg, config, devices, table)
    changed = [k for k, size in changes.items() if size == (1250, 1250)]
    _check(
        built["changed_beams"] == len(changed) == 56
        and built["changed_segments"] == sum(counts[k] for k in changed),
        "Changed receiver count",
    )
    return {
        "model_sha256": model,
        "config_sha256": config,
        "build_sha256": stage._sha(receipt),
        "pairs_sha256": pair_sha,
        "fvd_nomination_sha256": nominated,
    }


def _bound(rows, manifest, targets):
    _match(rows, manifest["jobs"])
    _check(
        len({d["model_sha256"] for d in targets.values()}) == len(targets) == 7,
        "Repeated target or missing layout",
    )
    jobs, records = [], []
    for row, src in zip(rows, manifest["jobs"], strict=True):
        target = targets[src["layout"]]
        job = {
            **src,
            **target,
            "id": row["job"],
            "preview_sha256": row["parent"],
            "preview_config_sha256": src["config_sha256"],
            "trial_sha256": TRIAL_SHA,
            "check": [
                "python",
                "-B",
                "tools/preview50_queue/bind_trial.py",
                "check",
                "--job",
                row["job"],
            ],
        }
        job["p36_sha256"] = job.pop("parent_sha256")
        job["p36_config_sha256"] = job.pop("parent_config_sha256")
        jobs.append(job)
        records.append(
            {
                **row,
                "target_sha256": target["model_sha256"],
                "config_sha256": target["config_sha256"],
                "build_sha256": target["build_sha256"],
                "reason": "Bound only. Independent checks, runtime and resource review required",
            }
        )
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    result = dict(
        manifest,
        schema="TrialF-held-XY-v1",
        study="TrialF",
        jobs=jobs,
        preview_manifest_sha256=HELD_SHA,
        review32_jobs_sha256=JOBS_SHA,
        trial_sha256=TRIAL_SHA,
    )
    result["preview_build_pin"] = result.pop("build_pin")
    return result, out.getvalue().encode("utf8")


def _files(destination, files, create):
    if create:
        destination.mkdir(exist_ok=False)
        for name, data in files.items():
            with (destination / name).open("xb") as stream:
                stream.write(data)
    for name, data in files.items():
        _check((destination / name).read_bytes() == data, f"{name} changed")


def _motions(case, job):
    # Trial F exports are generated locally without a source EDB receipt.
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.ui import opensees_studio_inputs as studio

    owner = SimpleNamespace(
        root=case,
        model_sha256=job["model_sha256"],
        config_sha256=job["config_sha256"],
        source_edb_sha256=None,
    )
    linked = studio._linked_motions(owner)
    event = job["plan"]["event"]
    pair = [row for row in linked if row["event"] == event]
    original = stage.BASE / job["layout"] / stage.RUNS / job["baseline_run"]
    sources = stage._read(original / "Nonlinear_RC_Config.json")
    register = studio.register_rows()
    _check(job["plan"]["orientation"] == "XY", "Expected XY")
    for axis, component, row, ref in zip("xy", "AB", pair, job["records"], strict=True):
        _check(
            row["component"] == component
            and {k: row[k] for k in ("event", "component", "dt", "duration", "source_sha256")} == ref,
            "Bound A/B metadata changed",
        )
        # Never follow an arbitrary source path from a new link. The original
        # pair and its digests were independently checked by stage._job.
        path = require_unlinked_export_path(sources[axis + "_path"])
        _check(Path(row["source"]) == path, "Unrecognized source")
        checked, values = studio.read_checked_matched(path, register[event, component])
        samples = "".join(f"{value!r}\n" for value in values).encode("ascii")
        _check(
            checked["status"] == "SOURCE_REGISTER_MATCH"
            and checked["sha256"] == ref["source_sha256"]
            and len(values) == row["npts"]
            and hashlib.sha256(samples).hexdigest() == row["content_hash"],
            "Source and linked samples differ",
        )


def _coupling(case, job, path):
    # Read only. The solver's coupling_demand() would solve on a cache miss.
    from components.model import lintel_beam_hinge as hinge
    from components.model.lintel_demand_opensees import lintel_geometry

    saved = stage._read(path)
    state = job["plan"]["limit_state"]
    site = stage._read(case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/Site_Values.json")
    spectrum = {k: site[k] for k in ("I", "Z", "rmu", "omegau", "omegas", "soil")}
    spectrum.update(limit_state=state, damping=site.get("damping", 0.05))
    _check(
        saved["model_data_sha256"] == job["model_sha256"]
        and saved["model_config_sha256"] == job["config_sha256"]
        and saved["spectrum_config"] == spectrum,
        "Demand identity or site mismatch",
    )
    # Require the converted-model CQC rows, never a tabulated ETABS envelope.
    for row in saved["lintels"]:
        forces = {axis: row[f"v_{axis}_kN"] for axis in "XY"}
        _check(
            "object" in row
            and all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in forces.values())
            and row["vu_kN"] == max(forces.values()) == forces[row["governing_axis"]],
            "Inconsistent lintel envelope",
        )
    objects = hinge.lintel_objects()
    hinge._demand_values(
        saved, objects, {}, model_dir=case, basis="TBI", limit_state=state,
        support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED",
    )
    _check(
        saved["geometry"] == lintel_geometry(stage._read(case / stage.MODEL), objects),
        "Lintel geometry mismatch",
    )


def _receipt_holds(case, job):
    from components.inputs.export_mirror import require_unlinked_export_path

    model, config = job["model_sha256"], job["config_sha256"]
    studio = case / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio" / model
    motions = studio / "Motions/Linked_Motions.json"
    folder = case / stage.RUNS / "Coupling_Beam_Demand"
    name = f"{job['plan']['limit_state']}_TBI_{model[:12]}_{config[:12]}.json"
    holds = []
    invalid = (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, ArithmeticError)
    try:
        if require_unlinked_export_path(motions).is_file():
            _motions(case, job)
        else:
            holds.append("unlinked Trial F motions")
    except invalid:
        holds.append("invalid Trial F motions")
    try:
        path = require_unlinked_export_path(folder / name)
        if path.is_file():
            _coupling(case, job, path)
        else:
            holds.append("missing coupling demand")
    except invalid:
        holds.append("invalid coupling demand")
    return holds


def _check_job(job):
    import psutil
    from tools.preview50_queue.joint_review import joint_hold

    name = job["layout"]
    case = ROOT / "Cases" / name
    live = stage._read(stage.BASE / "Nonlinear_Queue/20261227_215741/Status.json")
    pending = sum(j["status"] != "DONE" for j in live["jobs"])
    holds = stage._resource_holds(
        pending,
        psutil.virtual_memory().available / 2**30,
        shutil.disk_usage(DEST).free / 2**30,
    )
    if len(live["jobs"]) != 131:
        holds.append("unrecognized P36 queue")
    if not stage._solved(ROOT / "Build" / f"Solved{name}.json", job):
        holds.append("missing or inconsistent Trial F elastic checks")
    if stage._attempted(case, DEST, job):
        holds.append("existing attempt")
    holds.extend(_receipt_holds(case, job))
    holds.append(joint_hold(ROOT.parent / "Cages", REVIEW.parent / "REVIEW_33", job))
    if job["fvd"]:
        holds.append("FVD nomination requires validation")
    holds.append(
        stage._runtime_hold(ROOT / "Engine", case).replace("Preview50", "Trial F")
    )
    print(job["id"], "HELD", " | ".join(holds))
    return 2


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify", "check"))
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.job and args.action != "check":
        parser.error("--job applies to check only")
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    changes = _schedule()
    rows, manifest = _sources()
    by_name = {job["layout"]: job for job in manifest["jobs"]}
    targets = {name: _target(job, changes) for name, job in by_name.items()}
    data, table = _bound(rows, manifest, targets)
    _files(
        DEST,
        {"HeldManifest.json": stage._encoded(data), "MatchedJobs.csv": table},
        args.action == "build",
    )
    print(len(data["jobs"]), "HELD trials", stage._sha(DEST / "HeldManifest.json"))
    if args.action == "check":
        jobs = [
            job for job in data["jobs"] if args.job is None or job["id"] == args.job
        ]
        if not jobs:
            parser.error("Unknown job")
        return max(_check_job(job) for job in jobs)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
