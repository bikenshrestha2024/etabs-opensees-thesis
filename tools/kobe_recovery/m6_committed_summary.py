"""Summarize a synchronized prefix of one direct M6 Kobe run, including cutbacks."""

import argparse
import csv
import json
import math
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from .m6_step_compare import EPS, FILES, digest, number, require, states
else:
    from m6_step_compare import EPS, FILES, digest, number, require, states


class IncompleteTail(ValueError):
    """A writer may still be appending to a history."""


def rows(stream):
    def lines():
        for line in stream:
            if not line.endswith("\n"):
                break
            yield line
        raise IncompleteTail(f"End of complete rows in {stream.name}")

    for row in csv.DictReader(lines(), strict=True):
        require(None not in row and None not in row.values(), "Ragged history row")
        yield row


def peak(store, key, t, value, **where):
    require(math.isfinite(value), f"Invalid {key}")
    if key not in store or abs(value) > store[key]["peak_abs"]:
        store[key] = dict(signed=value, peak_abs=abs(value), time_s=t, **where)


def devices(reader, links, stiffness, report):
    # states() reads the energy row, then exactly one row per device, including cutbacks.
    last = {}
    work = 0.0
    seen = 0
    for row in reader:
        t, tag = number(row, "time_s"), int(row["element_tag"])
        require(
            tag in links
            and row["force_response_type"] == "basicForce"
            and str(links[tag]["source_frame"]) == row["source_frame"],
            f"Invalid native device source at {t:g} s",
        )
        f = number(row, "signed_force_kN")
        u = number(row, "relative_displacement_m")
        stroke = 1000 * (u - f / stiffness[tag])
        if tag in last:
            prev_force, prev_u = last[tag]
            work += 0.5 * (prev_force + f) * (u - prev_u)
        last[tag] = (f, u)
        seen += 1
        if seen == len(links):
            seen = 0
            check = report["energy"]
            # Report the mismatch in kJ rather than inferring dissipation or a pass threshold.
            peak(check, "device_work_difference_kJ", t, work - check["device_kJ"])
            check["integrated_device_kJ"] = work
        item = report["devices"].setdefault(tag, {"source_frame": row["source_frame"]})
        for name, value in (("force_kN", f), ("piston_mm", stroke)):
            peak(item, name, t, value)
            peak(report["fvd"], name, t, value, tag=tag)
        yield row


def gauges(reader, report):
    residual = {}
    wall = report["wall_405"]
    for row in reader:
        group, key = row["group"], row["response"]
        if group in ("WALL_405_STRAIN_GAUGE", "WALL_405_BOTTOM_CUT"):
            t, value = number(row, "time_s"), number(row, "value")
            if key == "vertical_strain":
                peak(wall, key, t, value, gauge=row["tag"])
                peak(
                    wall,
                    "negative_strain" if value < 0 else "nonnegative_strain",
                    t,
                    value,
                    gauge=row["tag"],
                )
            elif key == "Fz_kN":
                peak(wall, key, t, value)
        elif group == "ASSEMBLED_EQUILIBRIUM":
            residual[key] = number(row, "value")
        elif group == "SOLVER_TEST":
            for kind in ("force_kN", "moment_kNm"):
                value = residual["max_" + kind]
                location = {}
                if kind + "_owner" in residual:
                    location = {
                        k: int(residual[kind + "_" + k]) for k in ("owner", "dof")
                    }
                    signed = residual[kind + "_signed"]
                    require(
                        math.isclose(abs(signed), value), "Inconsistent peak residual"
                    )
                    value = signed
                peak(report["residual"], kind, number(row, "time_s"), value, **location)
                if "owner" not in report["residual"][kind]:
                    report["residual"][kind].pop("signed", None)
            residual.clear()
        yield row


def energy(reader, report):
    for row in reader:
        t = number(row, "time_s")
        gap = (
            number(row, "input_kJ")
            + number(row, "gravity_work_kJ")
            - number(row, "sum_kJ")
        )
        report["device_kJ"] = number(row, "device_kJ")
        error = number(row, "error_kJ")
        require(math.isclose(gap, error, abs_tol=1e-8), "Energy gap mismatch")
        peak(report, "gap_kJ", t, error)
        peak(report, "relative_error", t, number(row, "relative_error"))
        yield row


def scan(folder, ticks, settings, links, stiffness, *, auto):
    report = {"wall_405": {}, "devices": {}, "fvd": {}, "residual": {}, "energy": {}}
    last = 0
    with ExitStack() as stack:
        streams = [
            rows(
                stack.enter_context(
                    (folder / (name + ".csv")).open(newline="", encoding="utf-8-sig")
                )
            )
            for name in FILES
        ]
        streams[3] = devices(streams[3], links, stiffness, report)
        streams[4] = gauges(streams[4], report)
        streams[5] = energy(streams[5], report["energy"])
        try:
            for t, _, _ in states(streams, ticks, settings, stiffness, report):
                last = round(t * 100)
        except IncompleteTail:
            if not auto or not last:
                raise
    if last < ticks:
        # Discard all quantities observed during the incomplete final interval.
        return scan(folder, last, settings, links, stiffness, auto=False)
    report["end_s"] = ticks / 100
    report["fvd"]["finite_tags"] = len(report["devices"])
    report["energy"]["gap_to_peak_input"] = (
        report["peak_error_kJ"] / report["peak_input_kJ"]
        if report["peak_input_kJ"]
        else None
    )
    return report


def summary(folder, end=None):
    def read(name):
        return json.loads((folder / (name + ".json")).read_bytes())

    p = read("Progress")
    accepted = number(p, "accepted_s")
    require(0.01 - EPS <= accepted <= 40.94 + EPS, "No usable 10 ms receipt")
    ticks = math.floor((accepted + EPS) * 100)
    if end is not None:
        require(math.isfinite(end) and 0 < end <= accepted + EPS, "Outside receipt")
        ticks = round(end * 100)
        require(ticks > 0 and abs(end - ticks / 100) < EPS, "Choose a 10 ms grid time")
    assembly = read("Native_Assembly_And_Gravity")
    scope = assembly["scope"]
    assignment = read("Native_Device_Assignment")
    trial = p.get("step_trial")
    require(
        p["scope"] == scope
        and p["orientation"] == scope["orientation"] in ("XY", "YX")
        and p["layout"] == scope["layout"] == assignment["layout"] == "M6"
        and p["target_s"] == 40.94
        and scope["motion"]["event"] == "Kobe"
        and scope["motion"]["runtime_dt_s"] == 0.01
        and assembly["gravity"]["gravity_frozen"] is True
        and scope["model_sha256"] == assignment["model_sha256"]
        and scope["input_sha256"] == digest(folder / "M6_Coupling_Research_Demand.json")
        and trial == assembly.get("step_trial"),
        "Inconsistent M6 Kobe receipts",
    )
    settings = (
        {"dt_s": 0.01, "tolerance": 1e-8, "max_iterations": 48}
        if trial is None
        else trial
    )
    require(
        settings["dt_s"] == 0.01
        and number(settings, "tolerance") > 0
        and settings["max_iterations"] > 0,
        "Invalid solver settings",
    )
    links = {r["tag"]: r for r in assignment["links"]}
    stiffness = {
        tag: number(assignment["selected"][r["group"]], "K") for tag, r in links.items()
    }
    require(
        len(links) == len(assignment["links"]) == 40
        and sorted(links) == sorted(scope["active_fvd_tags"])
        and min(stiffness.values()) > 0,
        "Invalid FVD schedule",
    )
    elapsed = number(p, "elapsed_dynamic_s")
    count = int(p["accepted_states"])
    require(elapsed > 0 and count >= 2, "Invalid receipt timing")
    report = scan(folder, ticks, settings, links, stiffness, auto=end is None)
    require(
        report["accepted_increments"] < count
        and (
            abs(report["end_s"] - accepted) > EPS
            or report["accepted_increments"] == count - 1
        ),
        "Accepted count mismatch",
    )
    return dict(
        folder=str(folder),
        engineering_acceptance=False,
        orientation=p["orientation"],
        scope={
            k: scope.get(k)
            for k in (
                "header_attachment",
                "wall_control",
                "recovery_policy",
                "model_sha256",
                "input_sha256",
                "builder_sha256",
            )
        },
        step_trial=trial,
        settings=settings,
        receipt={
            "status": p["status"],
            "accepted_s": accepted,
            "accepted_states": count,
            "failed_attempts": p["failed_attempts"],
            "elapsed_dynamic_s": elapsed,
            "wall_s_per_increment": elapsed / (count - 1),
            "wall_s_per_10ms": elapsed / (100 * accepted),
            "simulated_s_per_hour": 3600 * accepted / elapsed,
        },
        incomplete_tail=report["end_s"] < ticks / 100,
        **report,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--end", type=float, help="Strict positive 10 ms grid time, in seconds"
    )
    parser.add_argument(
        "--out", type=Path, help="Create a new JSON file instead of stdout"
    )
    args = parser.parse_args()
    data = json.dumps(summary(args.folder, args.end), allow_nan=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            print(data, file=stream)
    else:
        print(data)


if __name__ == "__main__":
    main()
