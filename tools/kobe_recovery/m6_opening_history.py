"""Accepted header forces and work for the M6 shared-node recovery diagnostic."""

import csv
import json
import math

HISTORY_FILE = "Opening_Shears.csv"


def material_state(op, tag):
    """Return signed slip (m), shear (kN) and material tangent (kN/m).

    build_lintel_beam_hinges puts the vertical spring first in the six-material
    zeroLength. The response order is stress, strain, tangent. No trial update.
    """
    values = op.eleResponse(tag, "material", 1, "stressStrainTangent")
    if values is None or len(values) != 3 or not all(map(math.isfinite, values)):
        raise ValueError("Invalid hinge material response at " + str(tag))
    shear, slip, tangent = values
    return slip, shear, tangent


class OpeningHistory:
    def __init__(self, op, directory, mapping, *, with_tangent=False):
        self.op = op
        self.path = directory / HISTORY_FILE
        if self.path.exists():
            raise FileExistsError(self.path)
        self.with_tangent = with_tangent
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
        if (
            len(self.headers) != 100
            or len({item[2] for item in self.headers.values()}) != 100
            or "829" not in self.headers
            or self.headers["829"][2] != 9000084
        ):
            raise ValueError("Expected all M6 shear hinges")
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
        current = {}
        for obj, (story, bay, tag, i, j) in self.headers.items():
            if self.with_tangent:
                u, v, tangent = material_state(self.op, tag)
                # Verify the slot and sign against independent channels at gravity.
                if t == 0:
                    slip, shear = self._state(tag, i, j)
                    if not (
                        math.isclose(slip, u, abs_tol=1e-12, rel_tol=1e-10)
                        and math.isclose(shear, v, abs_tol=1e-8, rel_tol=1e-10)
                    ):
                        raise ValueError("Hinge material mismatch at " + str(tag))
            else:
                u, v = self._state(tag, i, j)
            last, force, work, prior = self.previous.get(obj, (u, v, 0.0, 0.0))
            delta = u - last
            work += 0.5 * (force + v) * delta
            if not math.isfinite(work):
                raise ValueError("Nonfinite hinge work")
            row = (t, obj, story, bay, tag, i, j, u, v, work, int(prior * delta < 0))
            rows.append((*row, tangent) if self.with_tangent else row)
            current[obj] = u, v, work, delta or prior
        with self.path.open("x" if t == 0 else "a", newline="") as f:
            writer = csv.writer(f)
            if t == 0:
                fields = [
                    "time_s",
                    "object",
                    "story",
                    "bay",
                    "tag",
                    "node_i",
                    "node_j",
                    "slip_m",
                    "shear_kN",
                    "signed_work_kJ",
                    "slip_reversal",
                ]
                if self.with_tangent:
                    fields.append("tangent_kN_per_m")
                writer.writerow(fields)
            writer.writerows(rows)
        self.previous = current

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
