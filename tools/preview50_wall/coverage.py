"""Check signed pier histories against accepted clocks without a solver.

Run python -B -m tools.preview50_wall.coverage ../outputs ../outputs/Study36/M5
to audit the original P36 Gorkha XY window with the gorkha.py fingerprints.
For another completed run, call audit() with its own expected identities.
This is a data coverage test. It cannot establish connection adequacy.

[REF docs/source/components/nonlinear_time_history/member_histories.py.md]
[REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
[REF docs/source/components/nonlinear_time_history/step_performance.py.md]
"""

import argparse
import hashlib
import json
import math
import os
import struct
from pathlib import Path

import numpy as np

if __package__:
    from . import gorkha as g
else:
    import gorkha as g

# Freeze the historical on-disk layout independently of future solver changes.
CHANNELS = (
    "V_kN",
    "N_kN",
    "M_kNm",
    "V_OUT_kN",
    "M_OUT_kNm",
    "T_kNm",
    "V_PLATE_kN",
    "N_PLATE_kN",
    "M_PLATE_kNm",
    "V_OUT_PLATE_kN",
    "M_OUT_PLATE_kNm",
    "T_PLATE_kNm",
)
BOUNDS = {
    0: "shear_kN",
    1: "vertical_kN",
    6: "plate_shear_kN",
    7: "plate_vertical_kN",
    8: "plate_moment_kNm",
    9: "plate_shear_out_kN",
    10: "plate_moment_out_kNm",
    11: "plate_torsion_kNm",
}
_check = g._require


def _group(idx, cuts, expected_cuts, expected_piers):
    _check(
        idx["first_column"] == "time_s"
        and idx["data"] == "Member_History.f32"
        and idx["units"] == "kN, m, rad, s"
        and idx["number"].startswith("float32, little endian"),
        "Unknown units or history encoding",
    )
    offset = 0
    groups = []
    for group in idx["groups"]:
        _check(group["first"] == offset, "Noncontiguous history")
        offset += len(group["members"]) * len(group["channels"])
        if group["category"] == "PIER":
            groups.append(group)
    _check(
        len(groups) == 1 and offset + 1 == idx["columns"], "Wrong group count or width"
    )
    group = groups[0]
    channels = tuple(group["channels"])
    _check(
        len(channels) in (6, 7, 9, 12) and channels == CHANNELS[: len(channels)],
        "Unknown channel order",
    )
    by_id = {f"{row['pier']}@{row['z_m']:g}": row for row in cuts}
    names = group["members"]
    _check(
        len(cuts) == len(by_id) == len(names) == expected_cuts
        and set(names) == by_id.keys()
        and len({r["pier"] for r in cuts}) == expected_piers,
        "Missing or duplicate cuts",
    )
    return group, [by_id[k] for k in names]


def _peak(cut):
    v = max(cut["shear_kN"], key=abs)
    _check(math.isfinite(v), "Bad peak")
    if "at_peak_shear_kN" in cut:
        split = cut["at_peak_shear_kN"]
        total = split["total"]
        _check(
            abs(total) == abs(v)
            and total in cut["shear_kN"]
            and math.isclose(
                total,
                split["plate"] + split["rc"] + split["link"],
                rel_tol=1.0e-10,
                abs_tol=1.0e-6,
            ),
            "Invalid peak split",
        )
        for name, bound in (
            ("plate", "plate_shear_kN"),
            ("link", "link_shear_kN"),
            ("rc", "rc_shear_kN"),
        ):
            lo, hi = cut[bound]
            _check(lo <= split[name] <= hi, "Peak split outside envelope")
    return np.float32(abs(v))


def _scan(stream, idx, cuts, clock, *, start, expected_cuts=375, expected_piers=225):
    _check(math.isfinite(start) and start >= 0, "Invalid record origin")
    group, cuts = _group(idx, cuts, expected_cuts, expected_piers)
    width = len(group["channels"])
    stride = 4 * idx["columns"]
    size = stream.seek(0, 2)
    _check(size > 0 and size % stride == 0, "Empty history or partial row")
    _check(
        len(clock) >= 2
        and clock[0] == 0
        and all(math.isfinite(b) and a < b for a, b in zip(clock, clock[1:])),
        "Invalid accepted clock",
    )
    mapping = {struct.pack("<f", v): i for i, v in enumerate(clock)}
    _check(len(mapping) == len(clock), "Ambiguous float32 times")
    by_time = {t: i for i, t in enumerate(clock)}
    indices = [i for i in BOUNDS if i < width]
    limits = np.array([[row[BOUNDS[i]] for i in indices] for row in cuts], dtype="<f4")
    _check(
        limits.shape == (len(cuts), len(indices), 2)
        and np.isfinite(limits).all()
        and np.all(limits[:, :, 0] <= limits[:, :, 1]),
        "Corrupt envelope",
    )
    low = np.full(limits.shape[:2], np.inf, dtype="<f4")
    high = -low
    targets = {}
    peaks = []
    for n, cut in enumerate(cuts):
        step = by_time.get(cut["peak_shear_time_s"])
        _check(step is not None, "Peak outside the accepted clock")
        targets.setdefault(step, []).append((n, _peak(cut)))
        peaks.append(
            dict(
                member=group["members"][n],
                peak_step=step,
                record_s=round(start + clock[step], 10),
                sample=None,
            )
        )
    samples = []
    cols = len(cuts) * width
    last = -1
    for sample in range(size // stride):
        stream.seek(sample * stride)
        step = mapping.get(stream.read(4))
        _check(
            step is not None and step > last,
            "Unaccepted, duplicate or reversed signed timestamp",
        )
        stream.seek(sample * stride + 4 * (1 + group["first"]))
        data = np.frombuffer(stream.read(cols * 4), dtype="<f4").reshape(
            len(cuts), width
        )
        _check(np.isfinite(data).all(), "Nonfinite pier history")
        values = data[:, indices]
        np.minimum(low, values, out=low)
        np.maximum(high, values, out=high)
        for n, demand in targets.get(step, ()):
            _check(abs(data[n, 0]) == demand, "Peak at wrong time")
            if "at_peak_shear_kN" in cuts[n] and width >= 7:
                split = cuts[n]["at_peak_shear_kN"]
                _check(
                    data[n, 0] == np.float32(split["total"])
                    and data[n, 6] == np.float32(split["plate"]),
                    "History and peak split disagree",
                )
            peaks[n]["sample"] = sample
        samples.append(
            dict(
                sample=sample,
                step=step,
                elapsed_s=clock[step],
                record_s=round(start + clock[step], 10),
            )
        )
        last = step
    _check(
        np.all(low >= limits[:, :, 0]) and np.all(high <= limits[:, :, 1]),
        "Sample outside envelope",
    )
    if len(samples) == len(clock):
        _check(
            np.array_equal(low, limits[:, :, 0])
            and np.array_equal(high, limits[:, :, 1]),
            "All-state extrema disagree",
        )
    missing = len(clock) - len(samples)
    covered = sum(p["sample"] is not None for p in peaks)
    return dict(
        status="ALL_STEPS" if not missing and width == 12 else "INCOMPLETE",
        accepted_states=len(clock),
        accepted_steps=len(clock) - 1,
        signed_states=len(samples),
        signed_steps=len(samples) - int(samples[0]["step"] == 0),
        missing_states=missing,
        cuts=len(cuts),
        piers=expected_piers,
        channels=group["channels"],
        missing_channels=CHANNELS[width:],
        checked_envelopes=[BOUNDS[i] for i in indices],
        missing_cells=(len(clock) * 12 - len(samples) * width) * len(cuts),
        peaks_with_sample=covered,
        peaks_with_12_channels=covered if width == 12 else 0,
        peaks_with_direct_shear_split=sum("at_peak_shear_kN" in r for r in cuts),
        sample_map=samples,
        peak_rows=peaks,
    )


def _sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _identity(summary, gate, rec, spec):
    plan = spec["plan"]
    _check(
        gate["status"] in ("TRUNCATED_DIAGNOSTIC", "FULL_DURATION_NUMERIC_SCREEN"),
        "No accepted completion gate",
    )
    trial = gate["status"] == "TRUNCATED_DIAGNOSTIC"
    _check(
        summary["status"]
        == ("COMPLETED_TRUNCATED_TRIAL" if trial else "COMPLETED_EXPLORATORY_RECORD")
        and summary["completion_gate"] == gate
        and summary["model_sha256"] == spec["model_sha256"]
        and summary["orientation"] == plan["orientation"]
        and summary["pair_id"] == plan["event"]
        and summary["record_start_s"] == plan.get("start_s", 0.0)
        and math.isclose(
            summary["physical_time_s"], gate["achieved_time_s"], abs_tol=1.0e-8
        ),
        "Different run, state or motion",
    )
    if trial:
        _check(
            math.isclose(
                plan["duration_s"], gate["requested_duration_s"], abs_tol=1.0e-8
            ),
            "Different requested duration",
        )
    _check(
        rec["status"] == "COMPLETE"
        and not rec["unread_elements"]
        and not rec["unavailable_responses"],
        "Recorder omissions",
    )


def audit(run, *, model_sha256, inputs_sha256):
    """Return the elapsed and record clocks, peak coverage and signed stream hashes.

    The completed run must have a native member index and float32 history.
    Channel completeness is independent of whole-record and design acceptance.
    [REF tools/preview50_wall/README.md]
    """
    root = Path(run)
    inputs = root / "Inputs.json"
    _check(_sha(inputs) == inputs_sha256, "Unexpected run inputs")
    spec = g._json(inputs)
    plan = spec["plan"]
    axis = plan["orientation"]
    _check(
        spec["model_sha256"] == model_sha256
        and plan["level"] == "NONLINEAR_RC"
        and axis in ("XY", "YX"),
        "Unexpected model or orientation",
    )
    folder = root / "NONLINEAR_RC" / axis
    base = f"BaseShear_RoofDisplacement_{axis}.csv"
    files = [
        base,
        "Step_Performance.csv",
        "Accepted_History_Completion_Gate.json",
        "Full_Recorder_Index.json",
        "Wall_Pier_Section_Forces.json",
        "Member_History_Index.json",
        "Member_History.f32",
    ]
    summary = folder / "Case_Summary.json"
    paths = [inputs, summary, *(folder / f for f in files)]

    def stamps():
        return [(p.stat().st_size, p.stat().st_mtime_ns) for p in paths]

    before = stamps()
    digests = {f: _sha(folder / f) for f in files}
    gate, rec, sections, idx = [g._json(folder / f) for f in files[2:6]]
    _identity(g._json(summary), gate, rec, spec)
    times = [float(r["time_s"]) for r in g._rows(folder / base)]
    _check(
        1
        < len(times)
        == gate["accepted_states"]
        == rec["samples"]
        == sections["samples"]
        and gate["time_monotonic"]
        and gate["accepted_channels_finite"]
        and all(
            math.isclose(times[-1], t, abs_tol=1.0e-8)
            for t in [
                gate["achieved_time_s"],
                gate["requested_duration_s"],
                rec["through_s"],
                sections["through_s"],
            ]
        ),
        "Partial or inconsistent clock",
    )
    i = 0
    for i, r in enumerate(g._rows(folder / "Step_Performance.csv"), 1):
        _check(
            i < len(times)
            and float(r["time_s"]) == float(f"{times[i]:.6g}")
            and float(r["dt_s"]) == float(f"{times[i]-times[i-1]:.6g}"),
            "Step clock disagreement",
        )
    _check(i == len(times) - 1, "Missing accepted steps")
    start = plan.get("start_s", 0.0)
    with (folder / files[-1]).open("rb") as stream:
        result = _scan(stream, idx, sections["cuts"], times, start=start)
    _check(
        before == stamps() and _sha(inputs) == inputs_sha256,
        "Recording changed during audit",
    )
    result.update(
        run=root.name,
        layout=spec["layout"],
        event=plan["event"],
        orientation=axis,
        limit_state=plan["limit_state"],
        start_s=start,
        record_status=gate["status"],
        model_sha256=model_sha256,
        source_sha256={"Inputs.json": inputs_sha256, **digests},
        scope="Zero-based state and sample indices. State zero is initialization. "
        "All steps refers only to signed total and plate actions. "
        "Separate RC and link actions require independent evidence. No design approval.",
    )
    return result


def _main():
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run = (
        args.outputs
        / "Depth650_4000/Cases/M5/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
        / g.RUN
    )
    result = audit(
        run, model_sha256=g.HASHES[g.MODEL], inputs_sha256=g.HASHES["Inputs.json"]
    )
    _check(
        all(g.HASHES[k] == v for k, v in result["source_sha256"].items()),
        "Changed P36 evidence",
    )
    target = next(r for r in result["peak_rows"] if r["member"] == g.PIER + "@4")
    rows = result["sample_map"]
    step = target["peak_step"]
    _check(
        target["sample"] is None and result["peaks_with_direct_shear_split"] == 0,
        "Recheck pinned peak",
    )
    result["focus"] = dict(
        **target,
        before=max(r["record_s"] for r in rows if r["step"] < step),
        after=min(r["record_s"] for r in rows if r["step"] > step),
        simultaneous_shear_split="UNAVAILABLE",
    )
    payload = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
    args.destination.mkdir(parents=True, exist_ok=True)
    with (args.destination / "Coverage.json").open(
        "x", encoding="utf8", newline="\n"
    ) as f:
        f.write(payload + "\n")
    print(
        {
            k: v
            for k, v in result.items()
            if k not in ("sample_map", "peak_rows", "source_sha256")
        }
    )


if __name__ == "__main__":
    _main()
