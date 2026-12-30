"""Read complete common Trial 1 damper states without touching the analysis."""
import csv
import hashlib
import json
import math
from collections import Counter
from contextlib import ExitStack
from itertools import islice
from pathlib import Path


def _require(valid, message):
    if not valid:
        raise ValueError(message)


def _json(path):
    return json.loads(path.read_bytes())


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _number(raw):
    value = float(raw)
    _require(math.isfinite(value), "Non-finite recorder value")
    return value


def _lines(stream, size, strict):
    # Never follow an append. One call reads at most the size at open.
    while size:
        line = stream.readline(size)
        if not line.endswith(b"\n"):
            _require(not strict, "Truncated final recorder row")
            return
        size -= len(line)
        yield line.decode("utf-8-sig")


def _stream(stack, path, strict):
    f = stack.enter_context(path.open("rb"))
    size = f.seek(0, 2)
    f.seek(0)
    return csv.DictReader(_lines(f, size, strict), strict=True)


def _inventory(data, layout):
    legs = _json(data / "Supplemental_FVD_Installation.json")["devices"]
    counts = Counter(d["storey"] for d in legs)
    _require(counts == ({13: 20, 25: 20} if layout == "M6" else {13: 20}), "FVD level inventory")
    _require(len({d["source_frame"] for d in legs}) == len(legs), "Repeated FVD host")
    _require({d["tag"] for d in legs} == set(range(710001, 710001 + len(legs))), "FVD tag inventory")
    for d in legs:
        p = d["parameters"]
        _require(d["kind"] == "FVD" and d["axis"] in ("X", "Y") and d["cd_factor"] == 1
                 and p["Cd"] == 5200 and p["alpha"] == 0.4
                 and math.isclose(p["K"], 362478.46104403114, rel_tol=1e-9), "Changed FVD inputs")
    return {d["tag"]: d for d in legs}


def _measure(data, legs, limit, strict):
    states = 0
    previous = {}
    last = 0.0
    error = 0.0
    values = {tag: dict(work_kJ=0.0) for tag in legs}
    with ExitStack() as stack:
        device = _stream(stack, data / "Device_Accepted_Step_History.csv", strict)
        balance = _stream(stack, data / "Energy_Balance.csv", strict)
        kinds = _stream(stack, data / "Energy_By_Member_Kind.csv", strict)
        for total, group in zip(balance, kinds, strict=strict):
            time = _number(total["time_s"])
            if time > limit + 1e-9:
                _require(not strict, "State after completed interval")
                break
            _require(time == _number(group["time_s"]), "Different work clocks")
            _require(time == 0 if not states else 0 < time - last <= 0.002500001, "Missing or repeated time")
            block = list(islice(device, len(legs)))
            if len(block) != len(legs):
                _require(not strict, "Incomplete final device group")
                break
            _require({int(r["element_tag"]) for r in block} == legs.keys(), "Missing or duplicate leg")
            for r in block:
                tag = int(r["element_tag"])
                _require(time == _number(r["time_s"]) and r["device_kind"] == "FVD"
                         and r["source_frame"] == str(legs[tag]["source_frame"])
                         and r["force_response_type"] == "basicForce", "Mismatched time, host or force channel")
                force = _number(r["signed_force_kN"])
                displacement = _number(r["relative_displacement_m"])
                velocity = _number(r["relative_velocity_m_s"])
                result = values[tag]
                if states:
                    old_force, old_disp = previous[tag]
                    result["work_kJ"] += (old_force + force) * (displacement - old_disp) / 2
                previous[tag] = force, displacement
                for key, value in (("force_kN", force), ("travel_mm", 1000 * displacement), ("speed_m_s", velocity)):
                    if abs(value) > result.get(key, -1):
                        result[key] = abs(value)
                        result["signed_" + key] = value
                        result[key.split("_")[0] + "_time_s"] = time
            work = math.fsum(v["work_kJ"] for v in values.values())
            error = max(error, abs(work - _number(total["device_kJ"])), abs(work - _number(group["Dampers_kJ"])))
            _require(error < 1e-6, "Terminal work differs from recorded energy")
            last = time
            states += 1
        if strict:
            _require(next(device, None) is None, "Extra device states")
    _require(states >= 2, "No common transient state yet")
    return values, states, last, error


def _sample_run(root, target, cutoff_s):
    identity = _json(target / "Identity.json")
    job = identity["job"]
    layout, plan = job["layout"], job["plan"]
    setup = root / "Setup.json"
    binding = identity["binding"]
    _require(layout in ("M2", "M4", "M6") and job["id"] == target.name == binding["job"]
             and job["study"] == "OutriggerBeamsT1" and job["plate_schedule_mm"] == [55] * 5 + [36] * 20
             and job["model_sha256"] == _json(setup)["cases"][layout]["model_sha256"] == binding["model_sha256"]
             and _digest(setup) == identity["setup_sha256"]
             and _digest(root / "Bars" / layout / "Verified.json") == identity["bars_sha256"]
             and _json(root / "Prepared" / target.name / "Identity.json") == identity, "Trial 1 identity mismatch")
    motion, axis, part = plan["event"], plan["orientation"], plan["peak_part"]
    folder = target / f"{layout}_{motion.replace(' ', '-')}_{axis}_ULS_{part}"
    _require(axis in ("XY", "YX") and folder.parent == target and target.name == "OutriggerBeamsT1_" + folder.name
             and _digest(folder / "Inputs.json") == binding["inputs_sha256"] == identity["inputs_sha256"]
             and plan["dt_s"] == 0.0025 and plan["tolerance"] == 1e-7 and plan["host_policy"] == "REPLACE"
             and plan["cd"] == 5200 and plan["alpha"] == 0.4 and plan["cd_factor"] == 1, "Trial 1 settings mismatch")
    _require(not any((p / "Failed.json").exists() for p in (target, folder)), "Failed interval")
    data = folder / "NONLINEAR_RC" / axis
    legs = _inventory(data, layout)
    inputs = _json(folder / "Inputs.json")
    _require(inputs["layout"] == layout and inputs["model_sha256"] == job["model_sha256"]
             and inputs["plan"] == plan and inputs["devices"] == list(legs.values()), "Installed devices differ from inputs")
    limit = _number(plan["duration_s"])
    receipt = target / "Finished.json"
    done = receipt.is_file()
    if done:
        f = _json(receipt)
        gate = f["gate"]
        _require(f["run"] == folder.name and _digest(target / "Identity.json") == f["identity_sha256"]
                 and _digest(folder / "Completed.json") == f["completed_sha256"]
                 and gate["status"] == "TRUNCATED_DIAGNOSTIC" and gate["time_monotonic"]
                 and gate["accepted_channels_finite"] and abs(gate["achieved_time_s"] - limit) < 1e-8
                 and f["cuts"]["peak_matches"] == 375, "Completion receipt mismatch")
    else:
        progress = _json(folder / "Control" / "Progress.json")
        _require(progress["orientation"] == axis and progress["event"] == motion
                 and progress["status"] not in ("FAILED", "STOPPED", "ABORTED"), "Check interval status")
        limit = min(limit, _number(progress["time_s"]))
    if cutoff_s is not None and cutoff_s < limit - 1e-9:
        done = False
        limit = cutoff_s
    values, states, last, error = _measure(data, legs, limit, done)
    if done:
        _require(states == gate["accepted_states"] == f["cuts"]["states"]
                 and abs(last - limit) < 1e-8, "Incomplete final coverage")
    return [dict(layout=layout, motion=motion, axis=axis, part=part, stage="INTERVAL DONE" if done else "PARTIAL",
                 time=last, level=d["storey"], device=tag, **values[tag], states=states,
                 leg_axis=d["axis"], bay=d["bay"], host=d["source_frame"], start_s=plan["start_s"],
                 duration_s=plan["duration_s"], max_ledger_error_kJ=error, run=target.name,
                 model_sha256=job["model_sha256"], inputs_sha256=identity["inputs_sha256"],
                 bars_sha256=identity["bars_sha256"], sign="UNVERIFIED", reason="")
            for tag, d in sorted(legs.items())]


def sample(out: Path, *, cutoff_s=None) -> list[dict]:
    """Read the complete states in each saved prefix. [REF docs/validation/20261230_FVD_M246/TRIAL_DEVICES.md]"""
    root = Path(out) / "OutriggerBeams/T1/Nonlinear_M0_M6"
    if cutoff_s is not None:
        cutoff_s = _number(cutoff_s)
        _require(cutoff_s > 0, "Cutoff must be positive")
    rows = []
    for target in sorted((root / "Runs").glob("OutriggerBeamsT1_M[246]_*")):
        try:
            rows.extend(_sample_run(root, target, cutoff_s))
        except (OSError, KeyError, TypeError, ValueError, csv.Error) as exc:
            rows.append(dict(layout=target.name.split("_")[1], motion=None, axis=None, part=None, stage="GAP",
                             time=None, level=None, device=None, force_kN=None, travel_mm=None,
                             speed_m_s=None, work_kJ=None, run=target.name, reason=str(exc)))
    return rows
