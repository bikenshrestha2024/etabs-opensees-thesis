"""Check cached wall layers across a committed-state refresh. [REF wall_scan.py.md]"""

import csv
import math
from pathlib import Path
from time import perf_counter

import numpy as np

LIMIT_KPA = 1e-7
POINTS, LAYERS, COMPONENTS = 4, 7, 5
SAMPLES = POINTS * LAYERS


def _append(path, rows):
    fresh = not path.exists()
    with path.open("x" if fresh else "a", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]))
        if fresh:
            writer.writeheader()
        writer.writerows(rows)


class WallScan:
    """One fixed assembly and new output directory. [REF wall_scan.py.md]"""

    def __init__(self, ops, folder, tags=None):
        full = tags is None
        if full:
            tags = [e for e in ops.getEleTags() if ops.eleType(e) == "ShellMITC4"]
        self.tags = tuple(sorted(tags))
        if (
            not self.tags
            or len(set(self.tags)) != len(self.tags)
            or (full and len(self.tags) != 4250)
        ):
            raise ValueError("Unexpected wall inventory")
        self.corners = []
        for e in self.tags:
            nodes = tuple(ops.eleNodes(e))
            if (
                ops.eleType(e) != "ShellMITC4"
                or len(nodes) != 4
                or len(set(nodes)) != 4
            ):
                raise ValueError(f"Invalid wall element {e}")
            self.corners.append(nodes)
        self.nodes = tuple(sorted(set().union(*self.corners)))
        self.summary = Path(folder) / "Wall_Scan.csv"
        self.details = Path(folder) / "Wall_Scan_Nodes.csv"
        if self.summary.exists() or self.details.exists():
            raise FileExistsError("Wall scan requires fresh files")
        self.before = None

    def _read(self, get):
        for e in self.tags:
            for g in range(1, POINTS + 1):
                for l in range(1, LAYERS + 1):
                    strain = get(e, "material", g, "fiber", l, "strain")
                    stress = get(e, "material", g, "fiber", l, "stress")
                    if len(strain) != COMPONENTS or len(stress) != COMPONENTS:
                        raise ValueError(f"Missing wall data at {e}/{g}/{l}")
                    yield strain, stress

    def _key(self, i):
        e, offset = divmod(int(i), SAMPLES)
        g, l = divmod(offset, LAYERS)
        return self.tags[e], g + 1, l + 1

    def _snapshot(self, ops):
        values = np.fromiter(
            self._read(ops.eleResponse),
            dtype=(np.float64, (2, COMPONENTS)),
            count=len(self.tags) * SAMPLES,
        )
        good = np.isfinite(values)
        if not good.all():
            i = good.argmin() // (2 * COMPONENTS)
            raise ValueError(f"Nonfinite wall data at {self._key(i)}")
        return values

    def capture(self, ops):
        """Call immediately after a successful step, before any force refresh."""
        if self.before is not None:
            raise ValueError("Unverified wall capture")
        start = perf_counter()
        clock = ops.getTime()
        if not math.isfinite(clock):
            raise ValueError("Nonfinite wall clock")
        self.before = (clock, self._snapshot(ops), perf_counter() - start)

    def _affected(self, clock, changed, peaks, before, after):
        # Assign each node the largest change in any incident wall. Keep strain
        # and stress locations independent in case their maxima differ.
        indices = {}
        for i in changed.tolist():
            for n in self.corners[i // SAMPLES]:
                prior = indices.setdefault(n, [i, i])
                for k in (0, 1):
                    if peaks[i, k] > peaks[prior[k], k]:
                        prior[k] = i
        rows = []
        for n, (i, j) in sorted(indices.items()):
            row = {
                "time_s": clock,
                "node": n,
                "max_strain_change": peaks[i, 0],
                "max_stress_change_kPa": peaks[j, 1],
            }
            for k, name, idx in ((0, "strain", i), (1, "stress_kPa", j)):
                e, g, layer = self._key(idx)
                a, b = before[idx, k], after[idx, k]
                c = int(np.abs(b - a).argmax())
                row.update(
                    {
                        name + "_" + field: value
                        for field, value in zip(
                            (
                                "element",
                                "point",
                                "layer",
                                "component",
                                "before",
                                "after",
                            ),
                            (e, g, layer, c + 1, a[c], b[c]),
                            strict=True,
                        )
                    }
                )
            rows.append(row)
        return rows

    def verify(self, ops):
        """Write the comparison and return a dict. The caller must enforce passed."""
        started = perf_counter()
        if self.before is None:
            raise ValueError("Missing wall capture")
        clock, before, cost = self.before
        if ops.getTime() != clock:
            raise ValueError("Wall comparison clock changed")
        after = self._snapshot(ops)
        with np.errstate(over="raise"):
            peaks = np.abs(after - before).max(axis=2)
        changed = np.flatnonzero(peaks.any(axis=1))
        strain, stress = peaks.max(axis=0).tolist()
        rows = self._affected(clock, changed, peaks, before, after)
        i = int(peaks[:, 1].argmax())
        e, g, layer = self._key(i)
        component = int(np.abs(after[i, 1] - before[i, 1]).argmax())
        report = {
            "time_s": clock,
            "wall_panels": len(self.tags),
            "wall_nodes": len(self.nodes),
            "vectors": len(peaks),
            "changed_vectors": len(changed),
            "affected_nodes": len(rows),
            "max_strain_change": strain,
            "max_stress_change_kPa": stress,
            "element": e,
            "point": g,
            "layer": layer,
            "component": component + 1,
            "before_kPa": float(before[i, 1, component]),
            "after_kPa": float(after[i, 1, component]),
            "passed": strain == 0 and stress <= LIMIT_KPA,
            "scan_seconds": cost + (perf_counter() - started),
        }
        if rows:
            _append(self.details, rows)
        _append(self.summary, [report])
        self.before = None
        return report
