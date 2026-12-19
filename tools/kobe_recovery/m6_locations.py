"""Associate rejected M6 equations with the assembled joint, then follow actual retries."""

import argparse
import os
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import re


def read(path):
    return json.loads(path.read_bytes())


def source_index(folder, axis):
    case = folder / "model"
    data = (case / "OpenSees_Complete_Model_Data_V118.json").read_bytes()
    model = json.loads(data)
    mapping = read(case / "OpenSees_Complete_Element_Map_V118.json")
    demand = read(folder / "M6_Coupling_Research_Demand.json")
    scope = read(folder / "Native_Assembly_And_Gravity.json")["scope"]
    digest = hashlib.sha256(data).hexdigest()
    if (
        scope["orientation"] != axis
        or scope["layout"] != "M6"
        or digest != scope["model_sha256"]
        or digest != demand["model_data_sha256"]
    ):
        raise ValueError("Native case, orientation and demand must agree")
    coords = {int(k): v for k, v in model["nodes"].items()}
    header = {r["object"]: r for r in demand["lintels"]}
    fractions = demand.get("top_edge_transfer", {}).get("fractions", [])
    if fractions not in ([], [0.2, 0.4, 0.6, 0.8]) or len(header) != 100:
        raise ValueError("Unknown header spacing")
    active = set(scope["active_fvd_tags"])
    if len(active) != 40:
        raise ValueError("M6 requires 40 devices")
    members = defaultdict(set)
    header_nodes = defaultdict(set)
    for r in model["frames"]:
        kind = "FVD" if set(mapping["FRAME:" + r["object"]]) & active else r["category"]
        for n in r["nodes"]:
            members[n].add(kind + " " + r["object"])
    for r in model["shells"]:
        oid = r["object"]
        if oid in header:
            header_nodes[oid].update(r["nodes"])
        else:
            for n in r["nodes"]:
                members[n].add(r["category"] + " " + oid)
    # Resolve generated nodes by native builder order, never attach a frame by area ID.
    new = max(coords) + 1
    for i, oid in enumerate(header):
        actual = mapping["AREA:" + oid]
        per = 3 + len(fractions)
        tags = [t for t in actual if 9000000 < t < 9500000]
        if tags != list(range(9000001 + per * i, 9000001 + per * (i + 1))) or len(
            actual
        ) != 9 + 3 * len(fractions):
            raise ValueError(
                f"Mismatch between native header map and register at {oid}"
            )
        ns = header_nodes[oid]
        pts = [coords[n] for n in ns]
        x, y, z = zip(*pts)
        if len(ns) != 9 or len(set(y)) != 1 or len(set(x)) != 3 or len(set(z)) != 3:
            raise ValueError("Unrecognized opening plane")
        low, high = min(x), max(x)
        mid = (min(z) + max(z)) / 2
        name = "HEADER " + oid
        for n in ns:
            members[n].add(name)
        members[new].add(name)
        coords[new] = [(low + high) / 2, y[0], mid]
        new += 1
        for f in fractions:
            for height in (mid, max(z)):
                members[new].add(name + " station")
                coords[new] = [low + (high - low) * f, y[0], height]
                new += 1
    tied = {
        n: {1, 2, 6} for floor in model["diaphragms"] for n in floor["slave_node_tags"]
    }
    for floor in model["diaphragms"]:
        n = floor["master_tag"]
        coords[n] = floor["master_xyz"]
        members[n].add("FLOOR MASTER")
        tied[n] = {3, 4, 5}
    for n in [*model["supports"], *read(folder / "Base_Transfer.json")["stations"]]:
        tied[int(n)] = set(range(1, 7))
    equations = 6 * len(coords) - sum(map(len, tied.values()))
    return digest, coords, members, tied, equations, active


def csv_rows(path):
    with path.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(line for line in f if line.endswith("\n"))


def recovery(commits, start, dt):
    new = next((r for r in commits if float(r["time_s"]) > start + 1e-10), None)
    return dict(
        next_s=float(new["time_s"]) if new else None,
        next_dt_s=float(new["dt_s"]) if new else None,
        reached_target=bool(
            commits and float(commits[-1]["time_s"]) >= start + dt - 1e-10
        ),
    )


def point(item, index):
    _, coords, members, tied, _, _ = index
    owners = item["node_dofs"]
    if len(owners) != 1:
        raise ValueError(f"Ambiguous correction {owners}")
    n, dof = owners[0]["node"], owners[0]["dof"]
    if (
        not 1 <= dof <= 6
        or dof in tied.get(n, set())
        or not members.get(n)
        or not math.isfinite(item["correction"])
    ):
        raise ValueError(f"Unresolved correction at {n} DOF {dof}")
    return dict(
        node=n,
        dof=("UX", "UY", "UZ", "RX", "RY", "RZ")[dof - 1],
        unit="m" if dof <= 3 else "rad",
        correction=item["correction"],
        equation=item["equation"],
        x_m=coords[n][0],
        y_m=coords[n][1],
        z_m=coords[n][2],
        attached=" | ".join(sorted(members[n])),
    )


def locate(folder, axis):
    index = source_index(folder, axis)
    committed = list(csv_rows(folder / "Committed_Iterations.csv"))
    if not committed:
        raise ValueError("No accepted history")
    starts = {round(float(r["time_s"]), 10) for r in committed} | {0.0}
    clock = float(committed[-1]["time_s"])
    rejects = folder / "Rejected_Iterations.csv"
    attempts = list(csv_rows(rejects)) if rejects.exists() else []
    results = []
    count = Counter()
    if attempts:
        with gzip.open(folder / "Rejected_Scans.jsonl.gz", "rt") as f:
            for i, r in enumerate(attempts, 1):
                try:
                    record = json.loads(next(f))
                except (EOFError, StopIteration):
                    if i != len(attempts):
                        raise ValueError("Missing older rejection scan")
                    break
                start = float(r["committed_s"])
                dt = float(r["dt_s"])
                scan = record["scan"]
                corrections = scan["last_iterate_correction"]
                if not (
                    record["attempt"] == int(r["attempt"])
                    and int(r["failure_index"]) == i
                    and scan["nodes_scanned"] == len(index[1])
                    and corrections["number_of_equations"] == index[4]
                    and scan["return_code"] == int(r["code"])
                    and math.isclose(dt, scan["attempt_dt_s"])
                    and abs(scan["analysis_time_s"] - start) < 1e-9
                    and round(start, 10) in starts
                ):
                    raise ValueError(f"Audit journal mismatch at {axis} attempt {i}")
                signature = (
                    not scan["nonfinite_nodes"]
                    and not scan["query_errors"]
                    and len(scan["nonfinite_elements"]) == 40
                    and {
                        a["tag"]
                        for a in scan["nonfinite_elements"]
                        if a["response"] == "globalForce"
                    }
                    == index[-1]
                )
                largest = corrections["largest"]
                if (
                    not largest
                    or largest[0]["node_dofs"] != json.loads(r["node_dofs"])
                    or largest[0]["equation"] != int(r["leading_equation"])
                ):
                    raise ValueError("Incorrect leading equation")
                for rank, item in enumerate(largest, 1):
                    info = point(item, index)
                    count[info["attached"]] += 1
                    results.append(
                        dict(
                            axis=axis,
                            attempt=record["attempt"],
                            start_s=start,
                            target_s=start + dt,
                            dt_s=dt,
                            method=r["algorithm"],
                            code=int(r["code"]),
                            rank=rank,
                            **info,
                            only_device_rollback=signature,
                            **recovery(committed, start, dt),
                        )
                    )
    leads = [r for r in results if r["rank"] == 1]
    out = dict(
        axis=axis,
        folder=folder.name,
        through_s=clock,
        model=index[0],
        equations=index[4],
        journal_rows=len(attempts),
        scans=len(leads),
        rolled_back_40=sum(r["only_device_rollback"] for r in leads),
        targets_recovered=sum(r["reached_target"] for r in leads),
        locations=len(results),
        top_groups=count.most_common(10),
        last=leads[-1] if leads else None,
    )
    return out, results


def run(root):
    folders = read(root / "Pair.json")
    dest = root / "Load_Path"
    dest.mkdir(exist_ok=True)
    reports = []
    rows = []
    for axis in ("XY", "YX"):
        name = folders[axis]
        if not re.fullmatch(axis + r"(?:_\d+)?", name):
            raise ValueError("Invalid case")
        receipt, samples = locate(root / name, axis)
        reports.append(receipt)
        rows.extend(samples)
    if reports[0]["model"] != reports[1]["model"]:
        raise ValueError("Mismatched assemblies")
    for title, items in [
        ("Corrections", rows),
        ("Rejections", [r for r in rows if r["rank"] == 1]),
    ]:
        path = dest / (title + ".csv")
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        with tmp.open("w", encoding="utf-8-sig", newline="") as f:
            if items:
                w = csv.DictWriter(f, fieldnames=list(items[0]))
                w.writeheader()
                w.writerows(items)
        tmp.replace(path)
    tmp = dest / f"Locations.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(reports, indent=2, allow_nan=False))
    tmp.replace(dest / "Locations.json")
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    for r in run(parser.parse_args().root):
        print(
            r["axis"],
            r["through_s"],
            r["targets_recovered"],
            "/",
            r["scans"],
            r["last"],
        )
