"""Verify matched local experiments independently of the running M6 histories."""

import csv
import hashlib
import json
import math
from itertools import islice

if __package__:
    from .m6_joint_checks import digest
else:
    from m6_joint_checks import digest


def experiments(root, model, hashes):
    def verify(file, expected=None):
        path = root / file
        actual = digest(path)
        if expected is not None and actual != expected:
            raise ValueError(f"Changed experiment file {file}")
        hashes[file] = actual
        return path

    def read(file, expected=None):
        return json.loads(verify(file, expected).read_bytes())

    slab = read("Slab/Checks.json")
    if slab["inputs"]["model/OpenSees_Complete_Model_Data_V118.json"] != model:
        raise ValueError("Mismatched floor study")

    def records(name):
        receipt = slab[name.lower()]
        with verify(f"Slab/{name}.csv", receipt["sha256"]).open(
            encoding="utf-8-sig"
        ) as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != receipt["rows"]:
            raise ValueError("Incomplete slab test")
        return rows

    trials = records("Cases")
    rotations = []
    for r in records("Comparisons"):
        rotations.append(
            [
                int(r["center"]),
                r["mesh"],
                float(r["committed_s"]),
                int(r["boundary_known"]),
                *(
                    1e6 * float(r[k + "_RY_rad"])
                    for k in ("observed", "predicted", "lower", "upper")
                ),
            ]
        )
    unit = []
    for r in trials:
        if r["load"] == "positive" and int(r["center"]) == 24706:
            unit.append(
                [
                    r["mesh"],
                    r["boundary"],
                    float(r["seat_UZ_m"]) * 1000,
                    float(r["center_RY_rad"]) * 1000,
                    float(r["equivalent_seat_Fz_kN"]),
                    float(r["equilibrium_error"]),
                ]
            )
    if len(unit) != 4 or len(rotations) < 4:
        raise ValueError("Missing slab comparison")
    jump = read("Law/Jump/compare_1.json")
    acceleration = []
    for key in ("noop", "jump"):
        name = f"{key}_1.json"
        q = read("Law/Jump/" + name, jump["inputs_sha256"][name])
        verify(f"Law/Jump/{key}_1.csv", q["csv_sha256"])
        verify("Law/Cyclic/Replay.json", q["replay_sha256"])
        if q["model"] != model or not math.isclose(q["accepted_s"], 2.65):
            raise ValueError("Mismatched jump control")
        ev = q["event"]
        after = jump[key]
        acceleration.append(
            [
                key,
                ev["max_six_after_kN"],
                ev["max_free_after_kN"],
                after["max_abs_a4080_y_m_s2"],
                after["max_free_kN"],
                after["peak_time_s"],
            ]
        )
    scheme = []
    for n in (19579, 19352):
        clock = set()
        for split in (1, 2):
            for folder, rule in (("Jambs", "Newmark"), ("TRBDF2", "TRBDF2")):
                key = f"{folder}/{n}_original_{split}_29000000"
                r = read(key + ".json")
                verify(key + ".csv", r["csv_sha256"])
                if (
                    r["node"],
                    r["model"],
                    r.get("integrator", "Newmark"),
                    r["fit"],
                    r["split"],
                ) != (n, model, rule, "original", split):
                    raise ValueError("Mismatched integration method or cut")
                clock.add(r["motion"])
                scheme.append(
                    [
                        n,
                        rule,
                        split,
                        r["accepted"],
                        r["retries"],
                        r["peak"]["free_kN"],
                        "Stopped" if r["unreliable"] else "Reached",
                    ]
                )
        if len(clock) != 1:
            raise ValueError("Motion changed during comparison")
    result = {
        "unit": unit,
        "rotations": rotations,
        "acceleration": acceleration,
        "scheme": scheme,
    }
    if (root / "Matrix/19352_web_2_29000000.json").exists():
        result["matrix"] = matrix_controls(read, verify, model)
    if (root / "Algorithms/12511_krylov_2_29350000.json").exists():
        result["strategies"] = solver_controls(read, verify, model)
        result["paired"] = paired(verify)
    if beam_available(root):
        result["beam829"] = beam_controls(root, read, verify, model)
    return result


BEAM_INPUTS = (
    "model/OpenSees_Complete_Model_Data_V118.json",
    "Native_Assembly_And_Gravity.json",
    "M6_Coupling_Research_Demand.json",
    "Thin_Floor_Trial.json",
)
BEAM_METHODS = ("newton", "search", "initial_current")


def beam_available(root):
    """Older studies and partially staged controls have no beam section."""
    files = [
        f"Reversal829_{trial}/{name}"
        for trial in ("1", "2", "smooth")
        for name in ("Results.json", "History.csv")
    ]
    files.extend(["Reversals/Rejected_XY.csv", "Reversals/Rejected_XY.json"])
    files.extend(
        "SharedPair/XY/" + name for name in (*BEAM_INPUTS, "Rejected_Iterations.csv")
    )
    return all((root / file).is_file() for file in files)


def beam_history(path, receipt):
    """Rebuild each accumulated spring work and envelope from accepted states only."""
    remaining = {
        (method, n, transient, slab)
        for method in BEAM_METHODS
        for slab in (True, False)
        for transient, counts in ((False, (10, 40, 100)), (True, (40, 80, 160, 320)))
        for n in counts
    }
    fields = (
        "shear_kN",
        "slip_m",
        "RY_rad",
        "free_force_kN",
        "free_moment_kNm",
        "balance_kN",
    )
    targets = (0.0, 0.005, -0.005, 0.005, 0.0)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        for case in receipt["cases"]:
            key = tuple(
                case[k] for k in ("method", "steps_per_leg", "transient", "slab")
            )
            n, accepted = case["steps_per_leg"], case["accepted"]
            if (
                key not in remaining
                or not 0 < accepted <= 4 * n
                or case["code"] != (0 if accepted == 4 * n else -3)
            ):
                raise ValueError("Incomplete or duplicate beam 829 case")
            remaining.remove(key)
            peaks = dict.fromkeys(fields, 0.0)
            shear = slip = work = 0.0
            for i in range(accepted):
                row = next(rows, None)
                if row is None or tuple(
                    row[k] for k in ("method", "steps_per_leg", "transient", "slab")
                ) != tuple(map(str, key)):
                    raise ValueError("Beam 829 case and history differ")
                leg, step = divmod(i, n)
                t = (i + 1) * 0.4 / n
                part = (step + 1) / n
                if receipt.get("smooth"):
                    part = (1 - math.cos(math.pi * part)) / 2
                displacement = targets[leg] + part * (targets[leg + 1] - targets[leg])
                values = {k: float(row[k]) for k in fields}
                work += (shear + values["shear_kN"]) * (values["slip_m"] - slip) / 2
                shear, slip = values["shear_kN"], values["slip_m"]
                if (
                    not all(map(math.isfinite, values.values()))
                    or not math.isclose(float(row["time_s"]), t, abs_tol=1e-10)
                    or not math.isclose(
                        float(row["displacement_m"]), displacement, abs_tol=1e-10
                    )
                    or not math.isclose(float(row["work_kJ"]), work, abs_tol=1e-10)
                ):
                    raise ValueError(
                        "Beam 829 displacement, clock or accumulated work differs"
                    )
                for field, value in values.items():
                    peaks[field] = max(peaks[field], abs(value))
            if any(
                not math.isclose(case[k], v, abs_tol=1e-12)
                for k, v in {**peaks, "work_kJ": work, "time_s": t}.items()
            ) or not math.isclose(case["shear_kN"], receipt["vn_kN"]):
                raise ValueError(
                    "Beam 829 summary differs from history or shear plateau"
                )
        if remaining or next(rows, None) is not None:
            raise ValueError("Incomplete beam 829 matrix or trailing samples")


def beam_controls(root, read, verify, model):
    base = "SharedPair/XY/"
    triangle, repeat, smooth = [
        read(f"Reversal829_{k}/Results.json") for k in ("1", "2", "smooth")
    ]
    # The first receipt predates the explicit smooth flag.
    if {"smooth": False, **triangle} != {"smooth": False, **repeat}:
        raise ValueError("Beam 829 triangle repeat differs")
    if (
        triangle.get("smooth", False) is not False
        or smooth["smooth"] is not True
        or triangle["case"] != "829"
        or any(
            triangle[k] != smooth[k]
            for k in ("case", "hashes", "native", "sy_m", "vn_kN")
        )
        or set(triangle["hashes"]) != set(BEAM_INPUTS)
        or triangle["hashes"][BEAM_INPUTS[0]] != model
    ):
        raise ValueError("Unmatched beam 829 control inputs")
    for name, expected in triangle["hashes"].items():
        verify(base + name, expected)
    scope = read(base + BEAM_INPUTS[1])["scope"]
    demand = read(base + BEAM_INPUTS[2])
    if (
        (scope["layout"], scope["orientation"]) != ("M6", "XY")
        or not scope["header_attachment"]
        == demand["header_attachment"]
        == "SHARED_NODES"
        or "top_edge_transfer" in demand
        or not scope["model_sha256"] == demand["model_data_sha256"] == model
        or scope["input_sha256"] != triangle["hashes"][BEAM_INPUTS[2]]
    ):
        raise ValueError("Wrong revised XY model for beam 829")
    rejected = read("Reversals/Rejected_XY.json")
    if rejected["folder"] != "XY" or any(
        rejected["inputs"][name] != triangle["hashes"][name] for name in BEAM_INPUTS[:3]
    ):
        raise ValueError("Unmatched XY rejection inputs")
    # Later retries may have been appended since this archived scan.
    with (root / base / "Rejected_Iterations.csv").open("rb") as f:
        prefix = b"".join(islice(f, rejected["journal_complete_rows"] + 1))
    if hashlib.sha256(prefix).hexdigest() != rejected["journal_complete_lines_sha256"]:
        raise ValueError("Revised XY journal prefix changed")
    with verify("Reversals/Rejected_XY.csv", rejected["csv_sha256"]).open(
        encoding="utf-8-sig"
    ) as f:
        rows = list(csv.DictReader(f))
    (event,) = [
        x for x in rejected["rows"] if x["object"] == "829" and x["attempt"] == 266
    ]
    if (
        {k: str(v) for k, v in event.items()} not in rows
        or (event["axis"], event["story"], event["bay"], event["algorithm"])
        != ("XY", "Story19", "W42", "Newton")
        or (event["committed_s"], event["attempted_s"]) != (2.5, 2.51)
        or (event["i"], event["j"], event["adjacent_node"], event["adjacent_rank"])
        != (17106, 25065, 24291, 1)
        or not event["both_ends"]
        or (event["sy_m"], event["vy_kN"]) != (triangle["sy_m"], triangle["vn_kN"])
        or not math.isclose(
            event["j_UZ_m"] - event["i_UZ_m"], event["correction_j_minus_i_m"]
        )
        or not math.isclose(
            event["correction_j_minus_i_m"] / event["sy_m"], event["correction_over_sy"]
        )
    ):
        raise ValueError("Unmatched beam 829 correction")
    verify("Reversal829_2/History.csv", triangle["history_sha256"])
    summary, slab = [], []
    for name, path, receipt in (
        ("Triangle", "1", triangle),
        ("Smooth", "smooth", smooth),
    ):
        beam_history(
            verify(f"Reversal829_{path}/History.csv", receipt["history_sha256"]),
            receipt,
        )
        cases = receipt["cases"]
        summary.append(
            [
                name,
                *(
                    sum(c["method"] == method and not c["code"] for c in cases)
                    for method in BEAM_METHODS
                ),
                max(c["shear_kN"] for c in cases),
                1000 * max(c["slip_m"] for c in cases),
                max(c["free_force_kN"] for c in cases),
                max(c["balance_kN"] for c in cases),
            ]
        )
        for c in cases:
            if c["method"] == "initial_current" and c["slab"]:
                if c["code"]:
                    raise ValueError("Stopped initial-then-current beam 829 comparison")
                n = c["steps_per_leg"]
                slab.append(
                    [
                        name,
                        c["transient"],
                        n,
                        400 / n if c["transient"] else None,
                        c["accepted"],
                        c["shear_kN"],
                        1000 * c["slip_m"],
                        c["work_kJ"],
                    ]
                )
    return {
        "event": event,
        "summary": summary,
        "slab": slab,
        "native": triangle["native"],
        "triangle_sha256": triangle["history_sha256"],
    }


def matrix_controls(read, verify, model):
    rows = []
    for node in (19579, 19352):
        clocks = set()
        for split in (1, 2):
            for fit, changes in (
                ("original", 0),
                ("web", 1),
                ("core", 40),
                ("both", 41),
            ):
                folder = "Jambs" if fit in ("original", "both") else "Matrix"
                key = f"{folder}/{node}_{fit}_{split}_29000000"
                r = read(key + ".json")
                verify(key + ".csv", r["csv_sha256"])
                if (
                    r["node"],
                    r["model"],
                    r["fit"],
                    r["split"],
                    r["changes"],
                    r["end"],
                    r.get("integrator", "Newmark"),
                ) != (node, model, fit, split, changes, 2.9, "Newmark"):
                    raise ValueError("Unmatched concrete region")
                for name, expected in r["inputs"].items():
                    if name not in ("WebFit.json", "Calibrated.json"):
                        raise ValueError("Unknown fit")
                    verify("Law/" + name, expected)
                clocks.add(r["motion"])
                rows.append(
                    [
                        node,
                        fit,
                        split,
                        r["accepted"],
                        r["retries"],
                        r["peak"]["free_kN"],
                        "Stopped" if r["unreliable"] else "Reached",
                        changes,
                    ]
                )
        if len(clocks) != 1:
            raise ValueError("Different matrix motion")
    return rows


def solver_controls(read, verify, model):
    rows = []
    for node in (19579, 12567, 19355, 12511):
        end = 2.9 if node == 19579 else 2.935
        methods = (
            ("krylov", "search", "bisection")
            if node == 19579
            else ("baseline", "krylov")
        )
        clocks = set()
        for split in (1, 2):
            for name in methods:
                key = f"Algorithms/{node}_{name}_{split}_{round(end * 1e7)}"
                r = read(key + ".json")
                verify(key + ".csv", r["csv_sha256"])
                if (r["node"], r["model"], r["name"], r["split"], r["end"]) != (
                    node,
                    model,
                    name,
                    split,
                    end,
                ):
                    raise ValueError("Changed algorithm test")
                if (
                    len(r["calls"]) != r["attempts"]
                    or sum(row[3] != 0 for row in r["calls"]) != r["retries"]
                ):
                    raise ValueError("Solver log mismatch")
                clocks.add(r["motion"])
                rows.append(
                    [
                        node,
                        name,
                        split,
                        r["accepted"],
                        r["retries"],
                        r["peaks"][0],
                        r["elapsed"],
                        end,
                    ]
                )
        if len(clocks) != 1:
            raise ValueError("Different recorded path")
    return rows


def paired(verify):
    """Maximum difference at common times divided by reference peak at those times."""
    rows = []
    for node in (12567, 19355, 12511):
        for split in (1, 2):
            series = []
            for method in ("baseline", "krylov"):
                f = verify(f"Algorithms/{node}_{method}_{split}_29350000.csv")
                with f.open(encoding="utf-8-sig") as stream:
                    data = list(csv.DictReader(stream))
                samples = {round(float(x["time_s"]), 10): x for x in data}
                if len(samples) != len(data) or max(samples) != 2.935:
                    raise ValueError("Time collision or truncated matching history")
                series.append(samples)
            a, b = series
            times = a.keys() & b.keys()
            row = [node, split, len(times)]
            for field in ("watch_m", "base_X_kN", "base_Y_kN", "base_Z_kN"):
                ref = max(abs(float(a[t][field])) for t in times)
                if not ref > 0:
                    raise ValueError("Reference response scale")
                row.append(
                    max(abs(float(a[t][field]) - float(b[t][field])) for t in times)
                    / ref
                )
            rows.append(row)
    return rows
