"""Read back P36 XY motion histories and identify missing Trial F links offline.

Run with python -B -m tools.preview50_queue.motion_audit from the checkout.
No solver, queue writes, motion publication or target scale assignment.
[REF tools/preview50_queue/README.md]
"""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.nbc105.constants import GRAVITY_M_S2
from components.ui import opensees_studio_inputs as studio

from . import bind_trial, elastic_trial, stage

_check = stage._check
DEST = stage.OUT / "Study36/Motions"
HISTORIES = {
    "Building_Nonlinear_history.csv": (b"ground_AccelX_m_s2", b"ground_AccelY_m_s2"),
    "Base_Motion_Audit.csv": (b"ground_X_m_s2", b"ground_Y_m_s2"),
}


def _record(path, ref, window, register):
    event, component = ref["event"], ref["component"]
    checked, values = studio.read_checked_matched(path, register[event, component])
    dt = ref["dt"]
    first, last = (round(window[k] / dt) for k in ("start_s", "end_s"))
    _check(
        checked["status"] == "SOURCE_REGISTER_MATCH"
        and checked["sha256"]
        == ref["source_sha256"]
        == window["record_sha256"][component]
        and checked["dt_s"] == dt
        and math.isclose(
            checked["end_time_s"], ref["duration"], rel_tol=0, abs_tol=1e-9
        )
        and 0 <= first < last < len(values) == round(ref["duration"] / dt) + 1
        and abs(first * dt - window["start_s"]) < 1e-9
        and abs(last * dt - window["end_s"]) < 1e-9
        and abs((last - first) * dt - window["duration_s"]) < 1e-9,
        f"{event} {component} source or interval mismatch",
    )
    samples = values[first : last + 1]
    # Studio's normalized sample format. Publish only the digest, never the records.
    digest = hashlib.sha256(
        "".join(f"{v!r}\n" for v in samples).encode("ascii")
    ).hexdigest()
    return samples, {
        "event": event,
        "component": component,
        "axis": {"A": "X", "B": "Y"}[component],
        "dt_s": dt,
        "full_end_s": ref["duration"],
        "full_samples": len(values),
        "first_index_0": first,
        "last_index_0": last,
        "window_samples": len(samples),
        "matched_sha256": ref["source_sha256"],
        "window_sha256": digest,
    }


def _commands(config, folder, plan, dt, pair_end):
    methods = stage._read(folder / "Ground_Acceleration_Recording_Method.json")
    mapping = stage._read(folder / "OpenSees_Bidirectional_Input_Commands.json")
    step = stage._read(folder / "NLTHA_Resolved_Integration_Step.json")
    _check(
        config["pair_id"] == plan["event"]
        and config["orientations"] == ["XY"]
        and config["record_start_s"] == plan["start_s"]
        and config["duration_s"] == plan["duration_s"]
        and config["dt_s"]
        == plan["dt_s"]
        == step["requested_dt_s"]
        == step["applied_dt_s"]
        and not step["source_waveform_changed"]
        and dt == step["component_bounds_s"]["record_dt_s"]
        and methods["input_source_units"] == ["g", "g"]
        and methods["conversion_factor_by_unit"]["g"] == GRAVITY_M_S2
        and methods["source_record_end_time_s"] == pair_end
        and methods["orientation"]
        == methods["excitation"]
        == mapping["orientation"]
        == "XY"
        and mapping["input_is_preprocessed_matched_record"]
        and mapping["simultaneous_two_horizontal_inputs"]
        and mapping["directions"] == [1, 2]
        and not mapping["vertical_dof_3_used"]
        and config["scale"]
        == methods["additional_spectral_scale"]
        == mapping["common_pair_scale_dimensionless"]
        == 1.0,
        "P36 timing, units, common scale or direction changed",
    )
    commands = mapping["commands"]
    for cmd, dof, axis, component in zip(commands, (1, 2), "XY", "AB", strict=True):
        _check(
            cmd["dof"] == dof
            and cmd["global_axis"] == axis
            and cmd["source_component"] == component
            and Path(cmd["source_path"]) == Path(config[axis.lower() + "_path"])
            and cmd["source_units"] == "g"
            and cmd["path_dt_s"] == dt
            and cmd["path_factor_m_s2"] == GRAVITY_M_S2
            and cmd["opensees_pattern_command"]
            == "ops.pattern('UniformExcitation', patternTag, dof, '-accel', tsTag)"
            and cmd["opensees_time_series_command"]
            == "ops.timeSeries('Path', tsTag, '-dt', dt, '-values', *values, '-factor', unit_factor * pair_scale)",
            f"Invalid P36 excitation for axis {axis}",
        )
    for key in ("path_series_tag", "uniform_excitation_pattern_tag"):
        _check(len({cmd[key] for cmd in commands}) == 2, f"Duplicate {key}")


def _history(path, channels):
    with path.open("rb") as f:
        header = f.readline().removeprefix(b"\xef\xbb\xbf").split(b",", 3)
        _check(header[:3] == [b"time_s", *channels], "Unexpected ground channels")
        for line in f:
            t, x, y, _ = line.split(b",", 3)
            yield float(t), float(x), float(y)


def _replay(folder, pair, dt, gate):
    """Interpolate matched source g at every accepted local time, including cutbacks."""
    streams = [
        _history(folder / name, channels) for name, channels in HISTORIES.items()
    ]
    previous = None
    count = 0
    max_error = [0.0, 0.0]
    for building, base in zip(*streams, strict=True):
        t = building[0]
        _check(
            building == base and all(map(math.isfinite, building)),
            "Ground histories disagree",
        )
        _check(
            (
                t == 0
                if previous is None
                else 0 < t - previous <= stage.SETTINGS["dt_s"] + 1e-12
            )
            and 0 <= t <= gate["achieved_time_s"],
            "Unexpected sample time",
        )
        index = t / dt
        for i, series in enumerate(pair):
            k = min(math.floor(index), len(series) - 2)
            weight = index - k
            _check(0 <= weight <= 1 + 1e-10, "Extrapolation outside record")
            value = GRAVITY_M_S2 * (series[k] + weight * (series[k + 1] - series[k]))
            error = abs(value - building[i + 1])
            _check(error <= 1e-9, f"Motion mismatch at {t} s, component {i+1}")
            max_error[i] = max(error, max_error[i])
        previous, count = t, count + 1
    _check(
        count == gate["accepted_states"] and previous == gate["achieved_time_s"],
        "Missing accepted state or endpoint",
    )
    return max_error


def _check_models(job):
    source = stage.BASE / job["layout"]
    target = bind_trial.ROOT / "Cases" / job["layout"]
    _check(
        stage._sha(source / stage.MODEL)
        == job["p36_sha256"]
        != job["model_sha256"]
        == stage._sha(target / stage.MODEL)
        and stage._sha(source / stage.CONFIG)
        == job["p36_config_sha256"]
        != job["config_sha256"]
        == stage._sha(target / stage.CONFIG),
        "Source or target model changed",
    )
    return source, target


def _audit():
    manifest = bind_trial.DEST / "HeldManifest.json"
    _check(stage._sha(manifest) == elastic_trial.PIN, "Held manifest changed")
    jobs = stage._read(manifest)["jobs"]
    _check(
        [(j["layout"], j["plan"]["event"]) for j in jobs] == stage.ORDER,
        "Job sequence changed",
    )
    windows = stage._read(
        stage.REPO / "REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json"
    )["intervals"]
    register = studio.register_rows()
    rows, records, models = [], {}, {}
    for job in jobs:
        name, plan = job["layout"], job["plan"]
        event = plan["event"]
        (window,) = [
            w
            for w in windows
            if (w["event"], w["order"], w["part"]) == (event, "XY", 1)
        ]
        stage._check_plan(plan, event, window["start_s"], window["duration_s"])
        key = (
            name,
            job["p36_sha256"],
            job["p36_config_sha256"],
            job["model_sha256"],
            job["config_sha256"],
        )
        if key not in models:
            models[key] = _check_models(job)
        source, target = models[key]
        run = source / stage.RUNS / job["baseline_run"]
        inputs = stage._read(run / "Inputs.json")
        config = stage._read(run / "Nonlinear_RC_Config.json")
        folder = run / "NONLINEAR_RC/XY"
        gate = stage._read(folder / "Accepted_History_Completion_Gate.json")
        stage._baseline_history(folder, plan["duration_s"])
        _check(
            job["state"] == "HELD"
            and window["component_in_X"] == "A"
            and stage._read(run / "Completed.json")["status"]
            == "NONLINEAR_RC_PROCESS_FINISHED"
            and not (run / "Failed.json").exists()
            and stage._sha(run / "Inputs.json") == job["baseline_inputs_sha256"]
            and inputs["layout"] == name
            and inputs["source_edb_sha256"] is None
            and inputs["model_sha256"]
            == config["expected_model_sha256"]
            == job["p36_sha256"]
            and inputs["config_sha256"] == job["p36_config_sha256"]
            and inputs["plan"] == plan
            and inputs["records"] == job["records"],
            f"{name} {event} P36 input or completion mismatch",
        )
        bind_trial._motions(
            source,
            dict(
                job,
                model_sha256=job["p36_sha256"],
                config_sha256=job["p36_config_sha256"],
            ),
        )
        a, b = job["records"]
        dt = a["dt"]
        pair_end = min(a["duration"], b["duration"])
        _check(
            dt == b["dt"] and pair_end == gate["full_record_duration_s"],
            "Source dt or duration",
        )
        _commands(config, folder, plan, dt, pair_end)
        pair = []
        for axis, ref in zip("xy", (a, b), strict=True):
            path = require_unlinked_export_path(config[axis + "_path"])
            values, row = _record(path, ref, window, register)
            _check(
                records.setdefault((event, axis), row) == row,
                "Different motion across layouts",
            )
            pair.append(values)
        x, y = _replay(folder, pair, dt, gate)
        link = (
            target
            / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
            / job["model_sha256"]
            / "Motions/Linked_Motions.json"
        )
        linked = require_unlinked_export_path(link).is_file()
        if linked:
            bind_trial._motions(target, job)
        rows.append(
            {
                "job": job["id"],
                "layout": name,
                "event": event,
                "order": "XY",
                "state": "ULS",
                "part": 1,
                "start_s": plan["start_s"],
                "end_s": window["end_s"],
                "duration_s": plan["duration_s"],
                "source_dt_s": dt,
                "p36_additional_scale": config["scale"],
                "p36_path_factor_m_s2": GRAVITY_M_S2,
                "requested_dt_s": plan["dt_s"],
                "min_dt_s": gate["min_accepted_step_s"],
                "accepted_states": gate["accepted_states"],
                "extra_steps": gate["accepted_states"]
                - 1
                - round(plan["duration_s"] / plan["dt_s"]),
                "max_abs_X_error_m_s2": x,
                "max_abs_Y_error_m_s2": y,
                "p36_replay": "VERIFIED",
                "trial_f_link": "VERIFIED" if linked else "MISSING",
                "trial_f_scale": "UNASSIGNED",
                "job_state": job["state"],
                "p36_inputs_sha256": job["baseline_inputs_sha256"],
                "p36_model_sha256": job["p36_sha256"],
                "trial_f_model_sha256": job["model_sha256"],
                "trial_f_config_sha256": job["config_sha256"],
            }
        )
    _check(
        len(records) == 4 and len(models) == 7,
        "Expected four components and seven targets",
    )
    return rows, list(records.values())


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Create a new Study36/Motions receipt"
    )
    args = parser.parse_args()
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    rows, records = _audit()
    summary = {
        "held_manifest_sha256": elastic_trial.PIN,
        "source_components": len(records),
        "verified_p36_windows": len(rows),
        "accepted_states": sum(r["accepted_states"] for r in rows),
        "extra_steps": sum(r["extra_steps"] for r in rows),
        "max_abs_error_m_s2": max(
            r[f"max_abs_{axis}_error_m_s2"] for r in rows for axis in "XY"
        ),
        "compared_streams": list(HISTORIES),
        "missing_trial_f_links": sum(r["trial_f_link"] == "MISSING" for r in rows),
        "original_seismomatch_factors": "Unverified. P36 1.0 is the additional scale on already matched records.",
        "scope": "P36 truncated diagnostic histories. No Trial F scale, excitation, launch or design acceptance.",
    }
    if args.write:
        dest = require_unlinked_export_path(DEST)
        dest.mkdir(parents=True, exist_ok=False)
        for name, data in (("MotionAudit.csv", rows), ("Sources.csv", records)):
            with (dest / name).open("x", newline="", encoding="utf8") as stream:
                writer = csv.DictWriter(
                    stream, fieldnames=list(data[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(data)
        with (dest / "Summary.json").open("x", encoding="utf8", newline="\n") as stream:
            print(json.dumps(summary, indent=2), file=stream)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    _main()
