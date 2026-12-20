"""Full tower state invariance at every accepted time. [REF assembly_scan.py.md]"""

import csv
import json
import math
from itertools import chain
from time import perf_counter

from . import coupling_scan, wall_scan


class AssemblyScan:
    def __init__(self, folder):
        self.folder = folder
        self.coupling_log = folder / "Coupling_Scan.csv"

    def bind(self, ops, model=None):
        self.wall = wall_scan.WallScan(ops, self.folder)
        mapping = json.loads(
            (
                (self.folder if model is None else model)
                / "model"
                / "OpenSees_Complete_Element_Map_V118.json"
            ).read_bytes()
        )
        ids = {
            key[5:]: tags
            for key, tags in mapping.items()
            if key.startswith("AREA:")
            and len(tags) == 9
            and 9000003 <= tags[2] <= 9000300
        }
        self.groups = coupling_scan.inventory(
            ops, {k: tags[2] for k, tags in ids.items()}
        )
        if len(self.groups) != 900 or [g.tag for g in self.groups] != [
            tag for tags in ids.values() for tag in tags
        ]:
            raise ValueError("Incomplete coupling assembly or changed mapping")
        incident = {}
        for tag, corners in zip(self.wall.tags, self.wall.corners, strict=True):
            for node in corners:
                incident.setdefault(node, []).append(tag)
        membership = coupling_scan.membership(self.groups)
        if len(membership) != 1000 or self.coupling_log.exists():
            raise ValueError("Unexpected coupling nodes or occupied output")
        with (self.folder / "Scan_Nodes.csv").open("x", newline="") as stream:
            log = csv.writer(stream)
            log.writerow(["node", "wall_elements", "opening_ids"])
            for n in sorted(incident.keys() | membership.keys()):
                log.writerow(
                    [
                        n,
                        " ".join(map(str, incident.get(n, []))),
                        " ".join(membership.get(n, [])),
                    ]
                )

    def capture(self, ops):
        self.wall.capture(ops)
        start = perf_counter()
        self.before = coupling_scan.capture(ops, self.groups)
        self.cost = perf_counter() - start

    def verify(self, ops):
        wall = self.wall.verify(ops)
        start = perf_counter()
        result = coupling_scan.compare(
            self.before, coupling_scan.capture(ops, self.groups)
        )
        events = result.pop("events")
        row = {
            "time_s": ops.getTime(),
            **result,
            "events": len(events),
            "scan_seconds": self.cost + perf_counter() - start,
        }
        fresh = not self.coupling_log.exists()
        with self.coupling_log.open("x" if fresh else "a", newline="") as stream:
            log = csv.DictWriter(stream, fieldnames=tuple(row))
            if fresh:
                log.writeheader()
            log.writerow(row)
        if events:
            with (self.folder / "Coupling_Events.json").open("x") as stream:
                json.dump(
                    {"time_s": ops.getTime(), "events": events}, stream, allow_nan=False
                )
        if not wall["passed"] or not result["balanced"]:
            raise ValueError(
                f"Wall or coupling state changed at {ops.getTime()} s. Inspect scan logs."
            )


def verify_history(folder):
    """Reject omitted gravity, subdivisions, shifted clocks and incomplete coverage."""
    with (
        (folder / "Wall_Scan.csv").open(newline="") as wall,
        (folder / "Coupling_Scan.csv").open(newline="") as beam,
        (folder / "Committed_Iterations.csv").open(newline="") as steps,
        (folder / "Scan_Nodes.csv").open(newline="") as inventory,
    ):
        nodes = list(csv.DictReader(inventory))
        n_walls = sum(bool(n["wall_elements"]) for n in nodes)
        if (
            n_walls != 4662
            or len(nodes) != 5062
            or len({int(n["node"]) for n in nodes}) != len(nodes)
            or sum(bool(n["opening_ids"]) for n in nodes) != 1000
        ):
            raise ValueError("Invalid wall or coupling node inventory")
        times = chain([0.0], (float(step["time_s"]) for step in csv.DictReader(steps)))
        for t, w, b in zip(
            times, csv.DictReader(wall), csv.DictReader(beam), strict=True
        ):
            if not (
                t == float(w["time_s"]) == float(b["time_s"])
                and int(w["wall_panels"]) == 4250
                and int(w["vectors"]) == 119000
                and int(w["wall_nodes"]) == n_walls
                and w["passed"] == "True"
                and float(w["max_strain_change"]) == 0
                and 0 <= float(w["max_stress_change_kPa"]) <= wall_scan.LIMIT_KPA
                and int(b["nodes"]) == 1000
                and int(b["elements"]) == 900
                and int(b["openings"]) == 100
                and b["balanced"] == "True"
                and int(b["events"]) == int(b["changed"]) == 0
                and float(b["max_displacement_change"]) == 0
                and all(
                    math.isfinite(float(b[k])) and float(b[k]) >= 0
                    for k in (
                        "max_force_change_kN",
                        "max_moment_change_kNm",
                        "max_slip_change_m",
                        "max_rotation_change_rad",
                    )
                )
            ):
                raise ValueError(f"Incomplete wall or coupling scan at {t} s")
