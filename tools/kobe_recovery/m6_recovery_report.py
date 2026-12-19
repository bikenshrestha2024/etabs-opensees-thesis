"""Verify matched local experiments independently of the running M6 histories."""

import csv
import json
import math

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
    result = dict(
        unit=unit, rotations=rotations, acceleration=acceleration, scheme=scheme
    )
    if (root / "Matrix/19352_web_2_29000000.json").exists():
        result["matrix"] = matrix_controls(read, verify, model)
    if (root / "Algorithms/12511_krylov_2_29350000.json").exists():
        result["strategies"] = solver_controls(read, verify, model)
        result["paired"] = paired(verify)
    return result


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
