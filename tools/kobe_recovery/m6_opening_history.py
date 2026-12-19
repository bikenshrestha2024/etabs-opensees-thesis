"""Accepted header forces and work for the M6 shared-node recovery diagnostic."""

import csv
import json
import math


class OpeningHistory:
    def __init__(self, op, directory, mapping):
        self.op = op
        self.path = directory / "Opening_Shears.csv"
        self.clock = 0.0
        self.headers = {}
        self.previous = {}
        demand = json.loads(
            (directory / "M6_Coupling_Research_Demand.json").read_bytes()
        )
        for row in demand["lintels"]:
            obj = row["object"]
            tags = [
                t
                for t in mapping["AREA:" + obj]
                if op.eleType(t).lower() == "zerolength"
            ]
            if len(tags) != 1 or obj in self.headers:
                raise ValueError("Expected a single shear spring at " + obj)
            tag = tags[0]
            i, j = op.eleNodes(tag)
            if i == j or op.nodeCoord(i) != op.nodeCoord(j):
                raise ValueError("M6 hinge endpoints")
            self.headers[obj] = (row["story"], row["bay"], tag, i, j)
            self.previous[obj] = (*self._state(tag, i, j), 0.0, 0.0)
        if (
            len({item[2] for item in self.headers.values()}) != 100
            or self.headers["829"][2] != 9000084
        ):
            raise ValueError("Expected all M6 shear hinges")
        if self.path.exists():
            raise FileExistsError(self.path)
        self._write(0.0)

    def _state(self, tag, i, j):
        op = self.op
        end = op.eleForce(tag)
        u = op.nodeDisp(j, 3) - op.nodeDisp(i, 3)
        if (
            len(end) != 12
            or not math.isfinite(u)
            or not math.isfinite(end[8])
            or not math.isclose(end[2], -end[8], abs_tol=1e-8, rel_tol=1e-10)
        ):
            raise ValueError("M6 spring force or slip at " + str(tag))
        return u, end[8]

    def _write(self, t):
        rows = []
        for obj, (story, bay, tag, i, j) in self.headers.items():
            u, v = self._state(tag, i, j)
            last, force, work, prior = self.previous[obj]
            delta = u - last
            work += 0.5 * (force + v) * delta
            if not math.isfinite(work):
                raise ValueError("Nonfinite hinge work")
            rows.append(
                (t, obj, story, bay, tag, i, j, u, v, work, int(prior * delta < 0))
            )
            self.previous[obj] = u, v, work, delta or prior
        with self.path.open("a", newline="") as f:
            writer = csv.writer(f)
            if not f.tell():
                writer.writerow(
                    "time_s object story bay tag node_i node_j slip_m shear_kN signed_work_kJ slip_reversal".split()
                )
            writer.writerows(rows)

    def record(self, time_s):
        if not math.isfinite(time_s) or not time_s > self.clock:
            raise ValueError("Opening history clock")
        self._write(time_s)
        self.clock = time_s


def screen_equilibrium(folder, t, metrics, weight):
    """Preserve the first extreme and require review without changing the solver."""
    path = folder / "Residual_Review.json"
    if metrics["max_force_kN"] > weight and not path.exists():
        with path.open("x", encoding="utf-8") as f:
            json.dump(
                dict(
                    time_s=t,
                    preload_kN=weight,
                    metrics=metrics,
                    reason="One free force exceeds total preload. Exclude from interpretation pending review.",
                ),
                f,
                allow_nan=False,
                indent=2,
            )
