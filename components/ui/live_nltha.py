"""Read-only, incremental peaks for the shared Studio NLTHA table.

[REF docs/source/components/ui/live_nltha.py.md]
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from components.nonlinear_time_history import aci_wall_shear, wall_coupling_checks as checks
from components.validation.response_checks import _peak_history_edge

_UNAVAILABLE = (OSError, KeyError, ValueError, IndexError, TypeError, ArithmeticError, csv.Error)


def _verified(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Different inputs in {path.name}")
    return json.loads(raw)


def _geometry(model):
    base, floors, edges = model["base_z_m"], [], []
    below = low = None
    for g in sorted(model["diaphragms"], key=lambda group: group["master_xyz"][2]):
        points = [model["nodes"][str(n)] for n in g["slave_node_tags"] if str(n) in model["nodes"]]
        name = "Storey_" + str(g["storey_number"])
        height = g["master_xyz"][2] - base
        if not height > 0:
            raise ValueError("Invalid floor height")
        floors.append(base)
        for axis, perp, sign in (("X", 1, -1), ("Y", 0, 1)):
            coords = [p[perp] for p in points]
            for pos in (min(coords), max(coords)):
                edges.append((name, low, axis, perp, sign, pos, g, below, height))
        base, below, low = g["master_xyz"][2], g, name
    if not edges:
        raise ValueError("Missing floor geometry")
    return floors, edges


class _Tail:
    """Read complete numeric recorder lines only. No change to the recorder or its buffers."""

    def __init__(self):
        self.offset = 0
        self.last = -1.
        self.peaks = {}

    def update(self, path, reduce_rows):
        if not path.is_file():
            return
        if path.stat().st_size < self.offset:
            self.__init__()
        with path.open("rb") as stream:
            if not self.offset:
                header = stream.readline()
                if not header.endswith(b"\n"):
                    return
                self.keys = next(csv.reader([header.decode("utf-8-sig").strip()]))
                self.offset = stream.tell()
            stream.seek(self.offset)
            while True:
                rows = []
                for _ in range(256):
                    line = stream.readline()
                    if not line.endswith(b"\n"):
                        break
                    vals = tuple(map(float, line.split(b",")))
                    if len(vals) != len(self.keys) or not all(map(math.isfinite, vals)):
                        raise ValueError("Invalid recorder row")
                    rows.append(dict(zip(self.keys, vals)))
                if rows:
                    for key, value in reduce_rows(rows).items():
                        self.peaks[key] = max(self.peaks.get(key, 0.), value)
                    self.last = rows[-1]["time_s"]
                    self.offset = stream.tell() - (len(line) if not line.endswith(b"\n") else 0)
                if len(rows) < 256:
                    return


class _Run:
    def __init__(self, root, direction, digest):
        self.root, self.digest = root, digest
        self.data = root / "NONLINEAR_RC" / direction
        self.building, self.hinges, self.storeys = _Tail(), _Tail(), _Tail()
        self.edges = self.design = self.wall_stamp = None
        self.ratios = {}

    def _response(self, rows):
        peaks, top = {}, self.edges[-1][0]                      # the edges are listed from the lowest floor up
        for axis in "XY":
            peaks["T" + axis] = max(abs(row[f"{top}_U{axis}_m"]) for row in rows)
            peaks["V" + axis] = max(abs(row[f"base_shear_{axis}_kN"]) for row in rows)
            peaks[axis] = max(_peak_history_edge(rows, *edge)[1] for edge in self.edges if edge[2] == axis)
        return peaks

    def _load_walls(self):
        report = json.loads((self.data / "NBC105_Annex_A_Walls.json").read_bytes())
        design = _verified(self.root / "Reinforcement_Design.json", self.config["expected_reinforcement_sha256"])
        if report["walls"]["model_sha256"] != self.digest or design["model_sha256"] != self.digest:
            raise ValueError("Different wall model")
        self.openings = [o["id"] for o in report["walls"]["openings"]]
        self.lengths = {"L" + tag + "_slip_m": row["ln_m"] for tag, row in report["coupling_beams"].items()}
        self.design = dict(walls=design["walls"], steel_fy_MPa=design["steel_fy_MPa"])

    def _rotation(self, rows):
        keys = [k for k in rows[0] if k.endswith("_slip_m")]
        return {"hinge": max(abs(row[k]) / self.lengths[k] for row in rows for k in keys)}

    def _forces(self, rows):
        return {k: max(abs(row[k]) for row in rows) for k in rows[0] if k.endswith(("_walls_VX_kN", "_walls_VY_kN"))}

    def _wall(self):
        path = self.data / checks.SECTIONS
        stamp = path.stat().st_mtime_ns, self.storeys.offset
        if stamp == self.wall_stamp or len(self.storeys.peaks) != 2 * len(self.bases):
            return
        cuts = checks._cut_envelopes(self.data)
        piers = [dict(pier=w["pier"], z_min_m=w["z_m"], thickness_mm=w["thickness_mm"],
                      length_mm=w["length_mm"], stress_limit_MPa=w.get("shear_stress_limit_MPa") or .62 * w["fck_MPa"] ** .5,
                      shear_kN=cuts[w["pier"]]) for w in self.design["walls"]]
        planes = checks.plane_rows(self.data, piers, self.openings)
        if not planes or path.stat().st_mtime_ns != stamp[0]:
            return
        run = dict(pier_checks=piers, plane_checks=planes, forces={k: [v] for k, v in self.storeys.peaks.items()},
                   index=dict(storey_base_z_m=self.bases))
        ratios = aci_wall_shear.highest(aci_wall_shear.rows_of_design(self.design, run))
        if set(ratios) == {"STOREY", "PIER"} and all(map(math.isfinite, ratios.values())):
            self.ratios, self.wall_stamp = ratios, stamp

    def read(self):
        result, walls = {}, {}
        try:
            if self.edges is None:
                self.config = json.loads((self.root / "Nonlinear_RC_Config.json").read_bytes())
                model = self.data.parent / "isolated_model" / "OpenSees_Complete_Model_Data_V118.json"
                if not model.exists():
                    model = Path(self.config["model_folder"]) / model.name
                self.bases, self.edges = _geometry(_verified(model, self.digest))
            self.building.update(self.data / "Building_Nonlinear_history.csv", self._response)
            p = self.building.peaks
            if p:
                result.update(peak_drift={a: p[a] for a in "XY"}, base_shear_peak_kN={a: p["V"+a] for a in "XY"},
                              peak_top_displacement_m={a: p["T"+a] for a in "XY"})
        except _UNAVAILABLE:
            return result
        try:
            if self.design is None:
                self._load_walls()
            self.hinges.update(self.data / "Coupling_Beam_History.csv", self._rotation)
            if self.hinges.peaks:
                walls["highest_beam_rotation_rad"] = self.hinges.peaks["hinge"]
        except _UNAVAILABLE:
            pass
        if self.design:
            try:
                self.storeys.update(self.data / "Storey_Forces_History.csv", self._forces)
                self._wall()
                if self.ratios:
                    walls["aci_wall_shear_use"] = self.ratios
            except _UNAVAILABLE:
                pass
        return dict(result, wall_checks=walls)


class LivePeaks:
    """One reader per window. Only active folders retain cursors.

    [REF docs/source/components/ui/live_nltha.py.md]
    """

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="studio-peaks")
        self.entries = {}

    def sample(self, saved, wait=False):
        """Return the latest available independent peaks without blocking Tk. The command line waits for them.

        [REF docs/source/components/ui/live_nltha.py.md]
        """
        card, root = saved["card"], saved["folder"]
        key = root, card["plan"]["orientation"], card["model_sha256"]
        run, future, result = self.entries.get(key) or (_Run(*key), None, {})
        if future is None or future.done():
            if future is not None:
                result = future.result()
            future = self.pool.submit(run.read)
            if wait:
                result = future.result()
            self.entries[key] = run, future, result
        return result

    def retain(self, active):
        """Forget previous runs when their final summaries become available.

        [REF docs/source/components/ui/live_nltha.py.md]
        """
        for key in list(self.entries):
            if key[0] not in active:
                self.entries.pop(key)[1].cancel()

    def close(self):
        """Release the reader when the form closes. [REF docs/source/components/ui/live_nltha.py.md]"""
        self.pool.shutdown(wait=False, cancel_futures=True)
