"""Read-only M6 damper weight sensitivity with optional private CSV export.

The original ledger is unchanged. All offsets mean alternative minus original.
The manufacturer's rounded clevis-base mass is for the damper configuration.
The straight HSS sensitivity ignores connection allowances, field detailing and
all unverified hardware. It is neither a fabrication schedule nor a design load.
"""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
ASSIGN = "Native_Device_Assignment.json"
G = 9.81
RHO = 7850.0
CB_MASS = 975.0
CATALOG = (
    "https://www.taylordevices.com/custom/pdf/brochures/"
    "Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1"
)


def read(path):
    return json.loads(path.read_bytes())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inventory(root):
    """Verify the archived source and return one mass and weight record per FVD."""
    root = Path(root)
    load = root / "Load_Path"
    audit = read(load / "Diagonal.json")
    plan = read(root / "Sizing/Plan.json")
    clearance = read(root / "Sizing/Sensitivity/Extender.json")
    (test,) = [r for r in clearance["cases"] if r["label"] == "Clearance only"]
    require(clearance["cb_mm"] == 1575, "Unexpected Taylor end configuration")
    raw = (root / "XY_02" / MODEL).read_bytes()
    model_hash = hashlib.sha256(raw).hexdigest()
    require(
        model_hash == plan["model_sha256"] == audit["fingerprints"][MODEL],
        "Different model",
    )
    model = json.loads(raw)
    del raw
    with (load / "Diagonal_Members.csv").open(encoding="utf-8-sig") as f:
        devices = [r for r in csv.DictReader(f) if r["kind"] == "FVD"]
    members = {r["source_frame"]: r for r in devices}
    links = plan["links"]
    require(
        len(links)
        == len(devices)
        == len(members)
        == len({r["solver_tag"] for r in links})
        == 40
        and set(members) == {r["source_frame"] for r in links}
        and Counter((x["level"], x["axis"], x["group"]) for x in links)
        == {
            (13, "X", "C"): 8,
            (13, "Y", "D"): 12,
            (25, "X", "E"): 8,
            (25, "Y", "F"): 12,
        },
        "Unexpected devices",
    )
    for folder in (root / "XY_02", root / "YX", load / "SharedPair/XY"):
        selection = read(folder / ASSIGN)
        require(
            selection["model_sha256"] == model_hash
            and selection["workbook_sha256"] == plan["workbook_sha256"]
            and selection["links"] == links
            and set(selection["selected"]) == set("CDEF")
            and all(
                (v["force_limit_kN"], v["travel_limit_mm"], v["Cd"], v["alpha"])
                == (3000, 125, 5471, 0.4)
                for v in selection["selected"].values()
            ),
            f"Changed selection in {folder.name}",
        )
    braces = [
        b
        for b in model["frames"]
        if b["category"] == "BRACE" and b["object"] in members
    ]
    frames = {b["object"]: b for b in braces}
    require(len(braces) == len(frames) == 40, "Missing or duplicate source brace")
    loads = defaultdict(list)
    for item in model["load_provenance"]:
        if item["component"] == "self_weight_brace":
            loads[item["source"]].append(item)
    result = []
    for link in sorted(links, key=lambda r: (r["level"], r["axis"], r["solver_tag"])):
        frame = link["source_frame"]
        member, brace = members[frame], frames[frame]
        i, j = link["nodes"]
        props = brace["properties"]
        require(
            i != j
            and [i, j] == brace["nodes"] == [int(member["i"]), int(member["j"])]
            and link["solver_tag"] == int(member["tag"])
            and link["level"] == int(member["storey"])
            and {member["i_host"], member["j_host"]} == {"wall", "column"},
            f"Host mismatch on frame {frame}",
        )
        source = "FRAME:" + frame
        records = loads[source]
        require(
            sorted(r["node"] for r in records) == sorted([i, j])
            and all(r["pattern"] == "Self Weight" for r in records),
            f"Expected two nodal self-weight loads for {source}",
        )
        ends = {r["node"]: r["downward_kN"] for r in records}
        proxy = math.fsum(ends.values())
        require(
            math.isfinite(proxy)
            and proxy > 0
            and math.isclose(proxy, brace["length"] * props["A"] * props["weight"])
            and math.isclose(proxy, float(member["original_weight_kN"]))
            and math.isclose(ends[i], ends[j]),
            f"Weight ledger mismatch for {source}",
        )
        group = link["group"]
        inputs = plan["groups"][group]["inputs"]
        cell = "Sizing!" + group
        area = inputs[cell + "49"] * 1e-6
        length = (link["chord_mm"] - clearance["cb_mm"]) / 1000
        require(
            math.isfinite(area)
            and area > 0
            and math.isfinite(length)
            and length > 0
            and inputs[cell + "13"] == "HSS"
            and inputs[cell + "17"] == 20870
            and math.isclose(area, props["A"])
            and math.isclose(inputs[cell + "50"], link["chord_mm"])
            and math.isclose(brace["length"] * 1000, link["chord_mm"])
            and math.isclose(length * 1000, test["length_mm"]),
            f"Project area, length or model mismatch for {source}",
        )
        hss = length * area * RHO
        damper = CB_MASS * G / 1000
        combined = (CB_MASS + hss) * G / 1000
        result.append(
            {
                "storey": link["level"],
                "axis": link["axis"],
                "group": group,
                "bay": link["bay"],
                "link_id": link["solver_tag"],
                "export_tag": link["export_tag"],
                "host_frame": frame,
                "host_section": props["section"],
                "node_i": i,
                "host_i": member["i_host"],
                "node_j": j,
                "host_j": member["j_host"],
                "ledger_source": source,
                "ledger_i_down_kN": ends[i],
                "ledger_j_down_kN": ends[j],
                "proxy_kN": proxy,
                "gravity_m_s2": G,
                "proxy_equivalent_kg": proxy * 1000 / G,
                "taylor_model": 20870,
                "end_condition": "clevis-base",
                "midstroke_mm": clearance["cb_mm"],
                "damper_kg": CB_MASS,
                "damper_kN": damper,
                "damper_minus_proxy_kN": damper - proxy,
                "chord_m": link["chord_mm"] / 1000,
                "rough_hss_clearance_m": length,
                "area_source": cell + "49",
                "project_area_mm2": inputs[cell + "49"],
                "assumed_steel_kg_m3": RHO,
                "rough_hss_kg": hss,
                "rough_hss_kN": hss * G / 1000,
                "damper_plus_rough_hss_kg": CB_MASS + hss,
                "damper_plus_rough_hss_kN": combined,
                "damper_plus_rough_hss_minus_proxy_kN": combined - proxy,
                "other_hardware_kg": "UNKNOWN",
                "scope": "Sensitivity only. Hardware allowance omitted. Pin inclusion unverified.",
                "taylor_metric_rev_2_2025": CATALOG,
            }
        )
    require(
        math.isclose(
            math.fsum(r["proxy_kN"] for r in result), audit["original_weight_kN"]["FVD"]
        ),
        "Aggregate ledger mismatch",
    )
    return result


def write_csv(output, rows):
    """Create a new private inventory and check every field after writing."""
    with output.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    verify_csv(output, rows)


def verify_csv(output, rows):
    """Compare a saved inventory to freshly derived rows without writing."""
    with output.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == list(rows[0]), "CSV header mismatch")
        saved = list(reader)
    require(
        saved == [{k: str(v) for k, v in r.items()} for r in rows],
        "CSV readback failed",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Archived M6_Edge_Kobe directory")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--out", type=Path, help="Create a new private CSV")
    group.add_argument(
        "--verify", type=Path, help="Check an existing CSV without writing"
    )
    args = parser.parse_args()
    rows = inventory(args.root)
    if args.verify:
        verify_csv(args.verify, rows)
    if args.out:
        write_csv(args.out, rows)
    print("Verified links", len(rows))
    for field in (
        "proxy_kN",
        "damper_kN",
        "damper_minus_proxy_kN",
        "rough_hss_kg",
        "damper_plus_rough_hss_kN",
        "damper_plus_rough_hss_minus_proxy_kN",
    ):
        print(field, math.fsum(float(r[field]) for r in rows))


if __name__ == "__main__":
    main()
