"""Localize retained Newton corrections against the shared M6 header plan.

[REF components/model/lintel_beam_hinge.py lintel_beam_hinge_plan and build_lintel_beam_hinges]
[REF components/nonlinear_time_history/failure_evidence.py _last_iterate_correction]
"""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .m6_end_transfer import need
    from .m6_live import read_pair, write
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from m6_end_transfer import need
    from m6_live import read_pair, write


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inventory(folder):
    from components.model import lintel_beam_hinge as builder
    from components.sections import coupling_beam_hinge, lintel_diagonal_design

    hashes = {}

    def read(name):
        raw = (folder / name).read_bytes()
        hashes[name] = digest(raw)
        return json.loads(raw)

    model = "model/" + builder.DATA_FILENAME
    filename = "M6_Coupling_Research_Demand.json"
    data = read(model)
    mapping = read("model/OpenSees_Complete_Element_Map_V118.json")
    demand = read(filename)
    scope = read("Native_Assembly_And_Gravity.json")["scope"]
    gauge = read("Failure_Window_Gauges.json")
    need(
        scope["layout"] == "M6"
        and scope["orientation"] == folder.name[:2]
        and scope["header_attachment"] == demand["header_attachment"] == "SHARED_NODES"
        and "top_edge_transfer" not in demand
        and scope["model_sha256"] == hashes[model] == demand["model_data_sha256"]
        and scope["input_sha256"] == hashes[filename],
        "Wrong shared attempt or changed demand",
    )
    plans = builder.lintel_beam_hinge_plan(
        data,
        "TBI",
        model_dir=folder / "model",
        demand_path=folder / filename,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    need(
        len(plans) == scope["shear_hinges"] == 100, "Incomplete shared header inventory"
    )
    for module in (builder, coupling_beam_hinge, lintel_diagonal_design):
        hashes[module.__name__] = digest(Path(module.__file__).read_bytes())
    # Check the staged research sy independently against prior isolated cyclic receipts, when present.
    reference = folder.parents[1] / "SharedModal/All_Cyclic_Checks.json"
    frozen = {}
    if reference.is_file():
        info = read("../../SharedModal/All_Cyclic_Checks.json")
        raw = reference.with_suffix(".csv").read_bytes()
        hashes["../../SharedModal/All_Cyclic_Checks.csv"] = digest(raw)
        need(
            info["summary_sha256"] == digest(raw)
            and info["demand_sha256"] == hashes[filename],
            "Cyclic reference belongs to another demand",
        )
        frozen = {
            row["object"]: row
            for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        }
        need(frozen.keys() == plans.keys(), "Incomplete cyclic reference")
    high = max(
        max(map(int, data["nodes"])), max(d["master_tag"] for d in data["diaphragms"])
    )
    shared = {p["mid_top"] for p in plans.values()}
    attached = defaultdict(lambda: defaultdict(list))
    count = Counter()
    for e in data["shells"]:
        key = "AREA:" + e["object"]
        if e["category"] == "FLOOR":
            for seat in shared.intersection(e["nodes"]):
                for node in e["nodes"]:
                    if node != seat:
                        attached[seat][node].append(mapping[key][count[key]])
        count[key] += 1
    headers = {}
    for ordinal, (oid, p) in enumerate(plans.items(), 1):
        tags = mapping["AREA:" + oid]
        stations = p["header_stations"]
        need(
            len(stations) == 3
            and not p.get("top_edge")
            and len(tags) == 9
            and tags[:3] == [9000000 + 3 * ordinal - k for k in (2, 1, 0)],
            f"Unrecognized native order at {oid}",
        )
        bottom, i, top = stations[1]
        need(
            top == p["mid_top"] and bottom == p["mid_bottom"] and attached[top],
            "Missing slab seat",
        )
        sy, vy = p["backbone"]["points"][0]
        need(sy > 0 and math.isfinite(sy), "Invalid model reference slip")
        if frozen:
            need(
                abs(float(frozen[oid]["yield_mm"]) * 0.001 - sy) < 1e-12,
                f"Changed sy at {oid}",
            )
        headers[oid] = {
            "object": oid,
            "story": p["story"],
            "bay": p["bay"],
            "spandrel": p.get("spandrel") or "—",
            "ends": [list(stations[0]), list(stations[2])],
            "depth_m": p["depth_m"],
            "element": tags[2],
            "i": i,
            "j": high + ordinal,
            "top": top,
            "bottom": bottom,
            "sy_m": sy,
            "vy_kN": vy,
            "adjacent": dict(attached[top]),
        }
    check = headers["474"]
    need(
        [check["i"], check["j"]] == gauge["hinge_nodes"]
        and check["element"] == gauge["spandrel_474_hinge"],
        "Header 474 gauge does not match reconstructed node pair",
    )
    return headers, hashes


def scan_lines(path):
    """Only use complete gzip members, including the checksum and length trailer."""
    if not path.is_file():
        return
    with path.open("rb") as stream:
        decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
        member = bytearray()
        while block := stream.read(65536):
            while block:
                member.extend(decoder.decompress(block))
                if not decoder.eof:
                    break
                for line in member.splitlines(keepends=True):
                    if not line.endswith(b"\n"):
                        return
                    yield bytes(line)
                block = decoder.unused_data
                member.clear()
                decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)


def retained(trace):
    if trace.get("status") != "RETAINED_SOLVER_CORRECTION":
        return {}
    need(trace["nonfinite_equations"] == 0, "Nonfinite retained equation")
    result = {}
    for rank, r in enumerate(trace["largest"], 1):
        owners = r["node_dofs"]
        if len(owners) != 1:
            continue
        key = owners[0]["node"], owners[0]["dof"]
        need(
            key not in result and math.isfinite(r["correction"]),
            "Repeated or invalid equation",
        )
        result[key] = rank, r["correction"]
    return result


def localize(hinge, values):
    """Use both actual spring endpoints in this scan. Never substitute the upper or lower arm."""

    def z(key):
        return values.get((hinge[key], 3), (None, None))

    ir, iv = z("i")
    jr, jv = z("j")
    _, top = z("top")
    _, bottom = z("bottom")
    adjacent = [(n, *values[n, 5]) for n in hinge["adjacent"] if (n, 5) in values]
    if not adjacent and all(v is None for v in (iv, jv, top, bottom)):
        return None
    node, rank, rotation = max(
        adjacent, key=lambda row: abs(row[2]), default=(None, None, None)
    )
    both = iv is not None and jv is not None
    delta = jv - iv if both else None
    ratio = delta / hinge["sy_m"] if both else None
    return {
        **{key: v for key, v in hinge.items() if key not in ("adjacent", "ends")},
        "i_rank": ir,
        "j_rank": jr,
        "i_UZ_m": iv,
        "j_UZ_m": jv,
        "both_ends": both,
        "correction_j_minus_i_m": delta,
        "correction_over_sy": ratio,
        "absolute_correction_over_sy": abs(ratio) if both else None,
        "top_UZ_m": top,
        "bottom_UZ_m": bottom,
        "adjacent_node": node,
        "adjacent_RY_rad": rotation,
        "adjacent_rank": rank,
        "adjacent_floor_elements": " ".join(map(str, hinge["adjacent"].get(node, ()))),
    }


def report(folder):
    headers, hashes = inventory(folder)
    scans = folder / "Rejected_Scans.jsonl.gz"
    journal = folder / "Rejected_Iterations.csv"
    with journal.open("rb") as source:
        raw = b"".join(line for line in source if line.endswith(b"\n"))
    entries = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    prefix = hashlib.sha256()
    events = []
    rows = []
    for index, (entry, line) in enumerate(
        zip(entries, scan_lines(scans), strict=False), 1
    ):
        rec = json.loads(line)
        scan = rec["scan"]
        t = float(entry["committed_s"])
        dt = float(entry["dt_s"])
        need(
            index == int(entry["failure_index"])
            and rec["attempt"] == int(entry["attempt"])
            and abs(scan["analysis_time_s"] - t) < 1e-9
            and abs(scan["attempt_dt_s"] - dt) < 1e-10
            and scan["algorithm"] == entry["algorithm"]
            and scan["return_code"] == int(entry["code"]) != 0,
            f"Rejection journal mismatch at {index}",
        )
        prefix.update(line)
        trace = scan["last_iterate_correction"]
        evidence = retained(trace)
        case = {
            "axis": folder.name[:2],
            "attempt": rec["attempt"],
            "failure_index": index,
            "committed_s": t,
            "attempt_dt_s": dt,
            "attempted_s": t + dt,
            "algorithm": entry["algorithm"],
        }
        matches = [m for h in headers.values() if (m := localize(h, evidence))]
        matches.sort(
            key=lambda r: (not r["both_ends"], -(r["absolute_correction_over_sy"] or 0))
        )
        rows.extend({**case, **m} for m in matches)
        events.append(
            {
                **case,
                "status": trace.get("status"),
                "retained_unique": len(evidence),
                "complete_pairs": sum(m["both_ends"] for m in matches),
                "rows": len(matches),
                "decompressed_line_sha256": digest(line),
            }
        )
    complete = [r for r in rows if r["both_ends"]]
    return {
        "folder": folder.name,
        "inputs": hashes,
        "script_sha256": digest(Path(__file__).read_bytes()),
        "journal_complete_rows": len(entries),
        "journal_complete_lines_sha256": digest(raw),
        "scans_read": len(events),
        "scans_pending": len(entries) - len(events),
        "decompressed_scan_prefix_sha256": prefix.hexdigest(),
        "complete_pairs": len(complete),
        "pairs_with_RY": sum(r["adjacent_node"] is not None for r in complete),
        "events": events,
        "rows": rows,
        "headers": headers,
        "scope": "Rejected Newton corrections only. j minus i is an increment in the retained solution "
        "vector. Dividing by the first model backbone displacement does not establish a "
        "physical slip, yield, demand, limit state, or cause of failure.",
    }


def publish(root, folder):
    data = report(folder)
    if not data["rows"]:
        print(folder.name, "No matched complete scan yet")
        return
    axis = folder.name[:2]
    need(read_pair(root / "SharedPair")[axis] == folder.name, "Active attempt changed")
    target = root / "Reversals" / ("Rejected_" + axis)
    target.parent.mkdir(exist_ok=True)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=data["rows"][0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data["rows"])
    write(target.with_suffix(".csv"), buffer.getvalue())
    data["csv_sha256"] = digest(target.with_suffix(".csv").read_bytes())
    write(
        target.with_suffix(".json"), json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
    print(
        folder.name,
        data["scans_read"],
        "rejections,",
        data["complete_pairs"],
        "pairs,",
        data["pairs_with_RY"],
        "with adjacent RY,",
        data["scans_pending"],
        "pending",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("load_path", type=Path)
    cli.add_argument("--axis", choices=("XY", "YX"))
    args = cli.parse_args()
    root = args.load_path.resolve()
    for axis, name in read_pair(root / "SharedPair").items():
        if args.axis and axis != args.axis:
            continue
        folder = root / "SharedPair" / name
        if (
            not (folder / "Rejected_Iterations.csv").is_file()
            or not (folder / "Rejected_Scans.jsonl.gz").is_file()
        ):
            print(axis, "Awaiting rejection evidence")
            continue
        publish(root, folder)


if __name__ == "__main__":
    main()
