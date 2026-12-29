"""Record wall and coupling-beam demand in a nonlinear run and screen it after the run.

[REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
Wall steel is the user-supplied project web layout. Pier forces are signed sums over one cut at each
accepted step, with the stiff coupling-beam links that cross the cut. No row is a code acceptance.
"""
from __future__ import annotations

from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history import aci_wall_shear, wall_steel_plates

TARGETS = "Wall_Coupling_Targets.json"
WALLS = "Wall_Peak_Global_Force.out"
HINGE_FORCE = "Coupling_Beam_Peak_Force.out"
HINGE_SLIP = "Coupling_Beam_Peak_Deformation.out"
CHECKS = "Wall_Coupling_Checks.json"
SECTIONS = "Wall_Pier_Section_Forces.json"
SAVE_EVERY = 50     # accepted steps between two writes of the pier peaks
SCOPE = "SCREEN_NOT_ENGINEERING_ACCEPTANCE"


def shell_tags(payload, element_map):
    """Solver tag of every wall shell still in the domain, in source order.

    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    used, found = defaultdict(int), {}
    count = defaultdict(int)
    for shell in payload["shells"]:
        count[str(shell["object"])] += 1
    for index, shell in enumerate(payload["shells"]):
        name = str(shell["object"])
        tags = element_map.get("AREA:" + name, [])
        if shell["category"] == "SHEAR WALL" and len(tags) == count[name] and max(tags) < 9_000_000:
            found[index] = tags[used[name]]
        used[name] += 1
    return found


def attach(ops, payload, element_map, folder, hinges=None, peaks=None):
    """Start peak recorders on walls and coupling-beam hinges. Return the saved target list.

    ``peaks`` is the recorder set of the run, which saves the peaks in parts. Without it the files are written
    when the model is wiped.

    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    folder = Path(folder)
    shells = shell_tags(payload, element_map)
    present = set(ops.getEleTags())
    if not shells or not set(shells.values()) <= present:
        raise ValueError("Wall elements are missing from the assembled model.")
    walls = [[index, tag, [int(n) for n in ops.eleNodes(tag)]] for index, tag in sorted(shells.items(), key=lambda v: v[1])]
    def record(file, tags, request):
        if peaks is not None:
            peaks.add(file, tags, (request,))
        else:
            ops.recorder("EnvelopeElement", "-file", str(folder / file), "-ele", *tags, request)

    record(WALLS, [row[1] for row in walls], "globalForce")
    hinges = {str(k): int(v) for k, v in (hinges or {}).items()}
    order = sorted(hinges, key=hinges.get)
    if order:
        tags = [hinges[k] for k in order]
        record(HINGE_FORCE, tags, "force")
        record(HINGE_SLIP, tags, "deformation")
    atomic_json(folder / TARGETS, dict(walls=walls, hinges=order))
    return walls, order


PLATE_PEAKS = ("plate_shear_kN", "plate_vertical_kN", "plate_moment_kNm", "plate_shear_out_kN", "plate_moment_out_kNm", "plate_torsion_kNm")


class PierForces:
    """Peak simultaneous force of every pier cut, sampled at accepted steps.

    A cut lies just above the lower nodes of one element row. Its shear is the signed sum of the lower-node
    forces, so in-plane stresses that balance inside the pier cancel. Coupling-beam links and shear ties start
    at the pier edge nodes and run beside the wall, so their force on the lower jamb node belongs to the same cut.
    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """

    def __init__(self, ops, payload, model_sha256, element_map, folder):
        from components.model.lintel_beam_hinge import RIGID_LINK_TAG_BASE, RIGID_LINK_TAG_END

        self.ops, self.path = ops, Path(folder) / SECTIONS
        piers = _pier_shells(payload, model_sha256)
        tags = {index: [tag] for index, tag in shell_tags(payload, element_map).items()}
        if any(index not in tags for indices in piers.values() for index in indices):
            from components.nbc105.wall_section_actions import wall_elements

            tags = wall_elements(ops, payload, element_map)     # the elastic model splits some shells at wall edges
        starts = defaultdict(list)
        for tag in ops.getEleTags():
            if not RIGID_LINK_TAG_BASE < tag < RIGID_LINK_TAG_END:
                continue
            ends = [int(n) for n in ops.eleNodes(tag)]
            if len(ends) == 5:      # jamb shear tie: beam end, lower jamb node, upper jamb node, two of zero weight
                if ops.nodeCoord(ends[0], 3) > ops.nodeCoord(ends[1], 3) + 1e-6:
                    starts[ends[1]].append((tag, 6))
            elif len(ends) == 2:
                a, b = ends
                low, first = (a, True) if ops.nodeCoord(a, 3) < ops.nodeCoord(b, 3) else (b, False)
                starts[low].append((tag, 0 if first else 6))
        plates = wall_steel_plates.placed(ops)
        terms, self.cuts, self.plates = [], [], len(plates)
        for pier, indices in piers.items():
            rows = defaultdict(list)
            own = [(tag, 0) for index in indices for tag in tags[index]] + [(plates[index], 2) for index in indices if index in plates]
            for tag, part in own:
                ids = [int(n) for n in ops.eleNodes(tag)]
                z = np.array([ops.nodeCoord(n, 3) for n in ids])
                rows[round(float(z.min()), 3)] += [(tag, 6 * k, n, part) for k, n in enumerate(ids) if z[k] < z.mean()]
            for z, parts in sorted(rows.items()):
                cut = len(self.cuts)
                self.cuts.append(dict(pier=pier, z_m=z, axis=0 if pier.startswith("X") else 1))
                terms += [(tag, start, cut, part) for tag, start, _, part in parts]
                terms += [(tag, start, cut, 1) for n in {n for *_, n, _ in parts} for tag, start in starts.get(n, ())]
        self.tags = sorted({t[0] for t in terms})
        place = {tag: k for k, tag in enumerate(self.tags)}
        self.rows = np.array([place[t[0]] for t in terms])
        self.start = np.array([t[1] for t in terms])
        self.cut = np.array([t[2] for t in terms])
        self.part = np.array([t[3] for t in terms])
        self.axis = np.array([c["axis"] for c in self.cuts])
        self.lines = defaultdict(list)       # cuts of one wall line at one height, added at the same instant
        for k, c in enumerate(self.cuts):
            self.lines[c["pier"].rsplit("_", 1)[0], c["z_m"]].append(k)
        self.line_of = np.zeros(len(self.cuts), int)
        for row, cuts in enumerate(self.lines.values()):
            self.line_of[cuts] = row
        self.line_peak, self.line_when = np.full(len(self.lines), -1.), np.zeros(len(self.lines))
        self.low = np.full((len(self.cuts), 4 + (len(PLATE_PEAKS) if plates else 0)), np.inf)
        self.high = -self.low
        self.when = np.zeros(len(self.cuts))
        if self.plates:
            self.at_peak = np.zeros((len(self.cuts), 4))
            self.rc_min = np.full(len(self.cuts), np.inf)
            self.rc_max = -self.rc_min
        self.samples = 0
        # In-plane moment about the middle of the cut, from the vertical forces and the nodal couples.
        node_of = {(tag, start): int(ops.eleNodes(tag)[start // 6]) for tag, start, *_ in terms}
        along = np.array([ops.nodeCoord(node_of[t[0], t[1]], int(self.axis[t[2]]) + 1) for t in terms])
        ends = [along[(self.cut == c) & (self.part == 0)] for c in range(len(self.cuts))]
        self.arm = along - np.array([(v.min() + v.max()) / 2 for v in ends])[self.cut]
        self.latest = None

    def forces(self, shared=None):
        """Shear and axial force of each cut now, in kN: walls with their steel plates, then links.

        ``latest`` keeps the totals of shear, axial force and in-plane moment, then of the shear and the moment across the
        wall and of the torsion, in kN and m. With steel plates in the walls the shear, axial force and in-plane moment of the plate follow,
        then its shear and moment across the wall and its torsion.
        """
        table = np.zeros((len(self.tags), 24))
        for row, tag in enumerate(self.tags):
            value = self.ops.eleResponse(tag, "globalForce") or self.ops.eleResponse(tag, "globalForces")
            if shared is not None and value:
                shared[tag] = value
            table[row, :min(len(value), 24)] = value[:24]
        out = np.zeros((len(self.cuts), 4))
        shear = table[self.rows, self.start + self.axis[self.cut]]
        for column, value in ((0, shear), (1, table[self.rows, self.start + 2])):
            np.add.at(out, (self.cut, column + 2 * (self.part == 1)), value)
        in_x = self.axis[self.cut] == 0
        couple = np.where(in_x, -table[self.rows, self.start + 4], table[self.rows, self.start + 3])
        turning = self.arm * table[self.rows, self.start + 2] + couple
        moment = np.bincount(self.cut, turning, len(self.cuts))
        total = lambda part: np.bincount(self.cut, part, len(self.cuts))
        side = table[self.rows, self.start + 1 - self.axis[self.cut]]
        # Out of plane the nodes of a cut lie on one line, so only their couples give a moment. Shear across the wall twists it.
        out_couple = np.where(in_x, table[self.rows, self.start + 3], table[self.rows, self.start + 4])
        twist = np.where(in_x, 1., -1.) * self.arm * side + table[self.rows, self.start + 5]
        self.latest = np.column_stack([out[:, 0] + out[:, 2], out[:, 1] + out[:, 3], moment, total(side), total(out_couple), total(twist)])
        if self.plates:
            # Independent signed sum of the concrete wall elements including reinforcement.
            # The residual of total and plate also includes jamb links at some cuts.
            self.rc_now = total(np.where(self.part == 0, shear, 0.))
            self.latest = np.column_stack([self.latest, *(total(np.where(self.part == 2, value, 0.))
                                                          for value in (shear, table[self.rows, self.start + 2], turning, side, out_couple, twist))])
        return out

    def sample(self, time_s, *, shared=None):
        """Update the peaks from the current accepted state."""
        now = self.forces(shared)
        if not np.isfinite(now).all() or not np.isfinite(self.latest).all():
            raise ValueError("A pier force is not finite.")
        total = np.abs(now[:, 0] + now[:, 2])
        best = np.maximum(np.abs(self.low[:, 0]), np.abs(self.high[:, 0])) if self.samples else np.full(len(total), -1.)
        changed = total > best
        if self.plates:
            parts = np.column_stack([self.latest[:, 0], self.latest[:, 6], self.rc_now, now[:, 2]])
            if not np.allclose(parts[:, 0], parts[:, 1:].sum(axis=1), rtol=1e-10, atol=1e-6):
                raise ValueError("Pier shear does not close across plate, RC and jamb links.")
            self.at_peak[changed] = parts[changed]
            self.rc_min = np.minimum(self.rc_min, self.rc_now)
            self.rc_max = np.maximum(self.rc_max, self.rc_now)
        self.when[changed] = time_s
        line = np.abs(np.bincount(self.line_of, now[:, 0] + now[:, 2], len(self.lines)))
        self.line_when[line > self.line_peak] = time_s
        self.line_peak = np.maximum(self.line_peak, line)
        rows = np.column_stack([now[:, 0] + now[:, 2], now[:, 1] + now[:, 3], now[:, 2], now[:, 3], *self.latest[:, 6:].T])
        self.low, self.high = np.minimum(self.low, rows), np.maximum(self.high, rows)
        self.samples += 1
        self.time_s = time_s
        if self.samples % SAVE_EVERY == 1:
            self.save()

    def save(self):
        """Write the peaks so far. The run also calls this when it ends or stops."""
        names = ("shear_kN", "vertical_kN", "link_shear_kN", "link_vertical_kN") + (PLATE_PEAKS if self.plates else ())
        rows = [dict(pier=c["pier"], z_m=c["z_m"], peak_shear_time_s=float(t),
                     **{n: [float(lo[k]), float(hi[k])] for k, n in enumerate(names)})
                for c, t, lo, hi in zip(self.cuts, self.when, self.low, self.high)]
        if self.plates:
            for row, parts, lo, hi in zip(rows, self.at_peak, self.rc_min, self.rc_max):
                row.update(at_peak_shear_kN=dict(zip(("total", "plate", "rc", "link"), map(float, parts))),
                           rc_shear_kN=[float(lo), float(hi)])
        planes = [dict(line=line, z_m=z, piers=[self.cuts[k]["pier"] for k in cuts], shear_kN=float(v), peak_shear_time_s=float(t))
                  for ((line, z), cuts), v, t in zip(self.lines.items(), self.line_peak, self.line_when)]
        atomic_json(self.path, dict(samples=self.samples, through_s=float(self.time_s), cuts=rows, planes=planes))


def _cut_envelopes(folder):
    path = folder / SECTIONS
    if not path.is_file():
        return None
    values = defaultdict(list)
    for cut in json.loads(path.read_text(encoding="utf-8"))["cuts"]:
        forces = cut["shear_kN"]
        if len(forces) != 2 or not all(math.isfinite(v) for v in forces):
            raise ValueError("Invalid pier shear envelope for " + cut["pier"])
        values[cut["pier"]].extend(map(abs, forces))
    return {name: max(forces) for name, forces in values.items()}


def _span(name):
    """Line, bottom, top, start and end of a pier name such as X6_Z0-2.3_X6-8."""
    line, height, along = name.split("_")
    return line, *map(float, re.findall(r"[\d.]+", height)), *map(float, re.findall(r"[\d.]+", along))


def wall_planes(piers, openings):
    """Piers of one wall that an opening separates, {plane: [piers]}. A wall without openings is a plane of one pier.

    [REF NBC105-2025 Annex A §5.6(1), printed p. 79: shear strength at the horizontal planes through the openings]
    """
    gaps, joined = set(openings), []
    for name in sorted(piers, key=_span):
        line, bottom, top, start, end = _span(name)
        last = _span(joined[-1][-1]) if joined else None
        if last and last[:3] == (line, bottom, top) and f"{line}_Z{top:g}_gap{last[4]:g}-{start:g}" in gaps:
            joined[-1].append(name)
        else:
            joined.append([name])
    return {f"{group[0].rsplit('-', 1)[0]}-{_span(group[-1])[4]:g}": group for group in joined}


def _plane_peaks(folder):
    """Largest simultaneous shear of each wall line and height: [(piers, z, shear kN, time s)].

    Runs made before the live sum use the saved member histories. Those hold one value every 0.02 s.
    """
    from components.nonlinear_time_history import member_histories

    path = folder / SECTIONS
    if path.is_file():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if "planes" in saved:
            return [(p["piers"], p["z_m"], p["shear_kN"], p["peak_shear_time_s"]) for p in saved["planes"]]
    if not all((folder / name).is_file() for name in (member_histories.INDEX, member_histories.DATA)):
        return []
    histories, cuts = member_histories.SavedHistories(folder), defaultdict(list)
    names, channels, data = histories.group("PIER")
    for k, name in enumerate(names):
        pier, z = name.split("@")
        cuts[pier.rsplit("_", 1)[0], float(z)].append((pier, k))
    shear, found = np.asarray(data[:, :, list(channels).index("V_kN")], float), []
    for (_, z), parts in cuts.items():
        total = np.abs(shear[:, [k for _, k in parts]].sum(axis=1))
        found.append(([pier for pier, _ in parts], z, float(total.max()), float(histories.time[int(total.argmax())])))
    return found


def plane_rows(folder, piers, openings):
    """Shear stress of each whole wall on the planes through its openings, over the net area of its piers.

    [REF NBC105-2025 Annex A §5.2(1), §5.2(3)-(4) and §5.6(1), printed pp. 76-77 and 79]
    """
    size, rows = {p["pier"]: p for p in piers}, []
    peaks = _plane_peaks(Path(folder))
    for plane, members in wall_planes(size, openings).items():
        top = _span(members[0])[2]
        # A cut at the top of the openings runs through the coupling beams, so it is not a plane through openings.
        found = [(v, t) for names, z, v, t in peaks if set(names) == set(members) and z < top - 1e-3]
        if not found:
            continue
        shear, when = max(found)
        area = sum(size[m]["length_mm"] * size[m]["thickness_mm"] for m in members) / 1e6
        limit = min(size[m]["stress_limit_MPa"] for m in members)
        stress = shear / (0.8 * area) / 1000
        rows.append(dict(plane=plane, z_min_m=size[members[0]]["z_min_m"], piers=len(members), net_area_m2=area, shear_kN=shear,
                         peak_shear_time_s=when, stress_MPa=stress, stress_limit_MPa=limit, stress_ratio=stress / limit,
                         screen="STRESS_ABOVE_LIMIT" if stress >= limit else "WITHIN_SCREEN"))
    return rows


def _pier_shear(folder, peak, located, nodes, pier, *, sections=...):
    """Largest pier shear in kN and its basis."""
    if sections is ...:
        sections = _cut_envelopes(folder)
    if sections is not None:
        if pier not in sections:
            raise ValueError("Missing pier section forces for " + pier)
        return sections[pier], "SIMULTANEOUS_AT_ACCEPTED_STEPS"
    rows = defaultdict(lambda: np.zeros(2))
    for index in located[pier]:
        ids, value = peak[index]
        z = np.array([nodes[str(n)][2] for n in ids])
        rows[round(float(z.min()), 3)] += value[:, z < z.mean(), 0 if pier.startswith("X") else 1].sum(axis=1)
    return max(float(np.abs(v).max()) for v in rows.values()), "SIGNED_ENVELOPE_BOUND_WITHOUT_LINKS"


def _peaks(path, items, signed=False):
    """Absolute envelope row, one line per item, or the minimum and maximum rows when signed."""
    data = np.atleast_2d(np.loadtxt(path))
    if data.shape[0] != 3 or data.shape[1] % items or not np.isfinite(data).all():
        raise ValueError(f"{Path(path).name} is incomplete.")
    return data[:2].reshape(2, items, -1) if signed else data[2].reshape(items, -1)


def _grade(name):
    found = re.fullmatch(r"M(\d+(?:\.\d+)?)", str(name).strip(), re.I)
    if not found:
        raise ValueError(f"The wall material {name} has no M grade to read fck from.")
    return float(found[1])


def review(payload, model_sha256, folder, *, plan=None, material_basis=None, complete=False, design=None, save=True):
    """Check pier shear and coupling beams from the recorded peaks and save the result.

    [REF NBC105-2025 Annex A §§5.2, 5.5, printed pp. 76–79]
    [REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
    """
    from components.nonlinear_time_history.wall_boundary_mapping import review_nbc_wall_model

    folder = Path(folder)
    targets = json.loads((folder / TARGETS).read_text(encoding="utf-8"))
    forces = _peaks(folder / WALLS, len(targets["walls"]), signed=True).reshape(2, len(targets["walls"]), 4, 6)
    peak = {index: (nodes, forces[:, k]) for k, (index, _, nodes) in enumerate(targets["walls"])}
    nodes = payload["nodes"]
    base = review_nbc_wall_model(payload, model_sha256, material_basis=material_basis)
    steel = next(row for row in base["model_steel"] if row["region"] == "WEB")["reference_layout"]
    ratio = lambda t: steel["curtains"] * math.pi * steel["vertical_bar_diameter_mm"] ** 2 / 4 / (t * steel["vertical_spacing_mm"])
    located = _pier_shells(payload, model_sha256)
    evidence, designed = {}, {row["pier"]: row for row in design["walls"]} if design else {}
    sections = _cut_envelopes(folder)
    for pier in base["piers"]:
        shear_kn, shear_basis = _pier_shear(folder, peak, located, nodes, pier["id"], sections=sections)
        t = pier["thickness_mm"]
        horizontal = steel["curtains"] * math.pi * steel["horizontal_bar_diameter_mm"] ** 2 / 4 / (t * steel["horizontal_spacing_mm"])
        evidence[pier["id"]] = dict(
            factored_shear_kn=shear_kn, vertical_ratio=ratio(t), horizontal_ratio=horizontal,
            fck_mpa=_grade(payload["shells"][located[pier["id"]][0]]["properties"]["material"]), fy_mpa=steel["steel_fy_MPa"],
            horizontal_spacing_mm=steel["horizontal_spacing_mm"], rectangular=True,
            bar_diameter_mm=steel["vertical_bar_diameter_mm"], bar_spacing_mm=steel["vertical_spacing_mm"],
            reinforcement_curtains=steel["curtains"])
        if designed:
            row = designed[pier["id"]]
            evidence[pier["id"]].update(
                vertical_ratio=row["vertical_steel_mm2"] / (row["length_mm"] * row["thickness_mm"]), horizontal_ratio=row["horizontal_ratio"],
                fck_mpa=row["fck_MPa"], fy_mpa=design["steel_fy_MPa"], horizontal_spacing_mm=row["horizontal_bars"][1],
                bar_diameter_mm=row["web_bars"][0], bar_spacing_mm=row["web_bars"][1])
    checked = review_nbc_wall_model(payload, model_sha256, material_basis=material_basis, wall_evidence=dict(
        model_sha256=model_sha256, source="Recorded NLTHA peaks and " + ("the calculated reinforcement design" if design else steel["source"]), piers=evidence))
    piers = []
    for pier in checked["piers"]:
        shear, given = pier["shear"], evidence[pier["id"]]
        tau, limit = shear["shear_stress_mpa"], shear["maximum_shear_strength_mpa"]
        provided = given["horizontal_ratio"] * pier["thickness_mm"] * given["horizontal_spacing_mm"]
        needed = shear["required_horizontal_mm2"]
        piers.append(dict(
            pier=pier["id"], z_min_m=pier["z_min_m"], length_mm=pier["wall_length_mm"], thickness_mm=pier["thickness_mm"],
            shear_kN=given["factored_shear_kn"], stress_MPa=tau, stress_limit_MPa=limit, stress_ratio=tau / limit,
            steel_needed_mm2=needed, steel_provided_mm2=provided, horizontal_ratio=given["horizontal_ratio"],
            screen="STRESS_ABOVE_LIMIT" if tau >= limit else "MORE_HORIZONTAL_STEEL" if needed > provided else "WITHIN_SCREEN"))
    planes = plane_rows(folder, piers, [o["id"] for o in checked["openings"]])
    floors = sorted(float(g["master_xyz"][2]) for g in payload.get("diaphragms") or ())
    plates = {name: row["plate_mm"] for name, row in designed.items() if row.get("plate_mm")}
    if plates:
        # Preserve gross historical reference values. Their numerator is the entire pier.
        # The exact split uses signed forces at the governing accepted step on the same cut.
        from components.nonlinear_time_history.composite_shear import rc_reference

        cuts = json.loads((folder / SECTIONS).read_bytes())["cuts"] if (folder / SECTIONS).is_file() else ()
        by_pier = defaultdict(list)
        for cut in cuts:
            by_pier[cut["pier"]].append(cut)
        for row in piers:
            name = row["pier"]
            row.update(shear_basis="TOTAL_ON_GROSS_RC_REFERENCE" if name in plates else "RC",
                       plate_mm=plates.get(name), net_rc_mm=row["thickness_mm"] - plates.get(name, 0.),
                       peak_cut_m=None, peak_s=None, signed_total_kN=None, signed_plate_kN=None,
                       signed_rc_kN=None, signed_link_kN=None, rc_peak_abs_kN=None, rc_peak_stress_MPa=None,
                       rc_reference_MPa=None, rc_bars_mm2_per_spacing=None, provided_mm2_per_spacing=None,
                       rc_reference_status="NO_EXACT_SPLIT" if name in plates else "PLAIN_RC")
            if name in plates and by_pier[name] and all("at_peak_shear_kN" in c for c in by_pier[name]):
                governing = max(by_pier[name], key=lambda c: max(map(abs, c["shear_kN"])))
                forces = governing["at_peak_shear_kN"]
                if not (math.isclose(abs(forces["total"]), row["shear_kN"], abs_tol=1e-6) and
                        math.isclose(forces["total"], forces["plate"] + forces["rc"] + forces["link"], abs_tol=1e-6)):
                    raise ValueError(f"Invalid composite peak for {name}.")
                row.update(peak_cut_m=governing["z_m"], peak_s=governing["peak_shear_time_s"],
                           signed_total_kN=forces["total"], signed_plate_kN=forces["plate"],
                           signed_rc_kN=forces["rc"], signed_link_kN=forces["link"],
                           rc_peak_abs_kN=max(abs(v) for c in by_pier[name] for v in c["rc_shear_kN"]))
                row.update(rc_reference(designed[name], design["steel_fy_MPa"], row["rc_peak_abs_kN"]))
        for plane in planes:
            plane["shear_basis"] = "TOTAL_ON_GROSS_RC_REFERENCE"
    aci = aci_wall_shear.run_rows(folder, piers, planes, design["steel_fy_MPa"] if design else steel["steel_fy_MPa"], [payload.get("base_z_m", 0.), *floors[:-1]], plates)
    beams = []
    if targets["hinges"]:
        count = len(targets["hinges"])
        force = np.abs(_peaks(folder / HINGE_FORCE, count)).reshape(count, -1)[:, 2]
        slip = np.abs(_peaks(folder / HINGE_SLIP, count))[:, 0]
        for name, v, s in zip(targets["hinges"], force, slip):
            row = plan[name]
            rotation = float(s) / row["ln_m"]
            table = row["table5"]
            beams.append(dict(
                beam=name, storey=row["story"], bay=row["bay"], shear_kN=float(v), capacity_kN=row["vn_kN"],
                shear_ratio=float(v) / row["vn_kN"], hinge_rotation_rad=rotation, plateau_rad=table["a"], strength_loss_rad=table["b"],
                screen="BEYOND_STRENGTH_LOSS" if rotation > table["b"] else "BEYOND_PLATEAU" if rotation > table["a"] else
                "YIELDED" if v >= 0.999 * row["vn_kN"] else "NOT_YIELDED"))
    result = dict(
        scope=SCOPE, model_sha256=model_sha256, record="FULL" if complete else "PARTIAL_RECORD", web_steel="CALCULATED_DESIGN" if design else steel,
        shear_basis=shear_basis,
        openings=len(checked["openings"]), openings_without_edge_steel=sum(o["detailing"] is None for o in checked["openings"]),
        piers=piers, planes=planes, aci_wall_shear=aci, coupling_beams=beams, coupling_model="HINGE" if beams else "WALL_ELEMENTS_NO_HINGE_ROTATION",
        summary=dict(piers=len(piers), pier_screens=_count(piers), beams=len(beams), beam_screens=_count(beams),
                     highest_pier_stress_ratio=max(p["stress_ratio"] for p in piers),
                     planes=len(planes), plane_screens=_count(planes),
                     highest_plane_stress_ratio=max((p["stress_ratio"] for p in planes), default=None),
                     aci_wall_shear_use=aci_wall_shear.highest(aci), aci_wall_shear_rule=aci_wall_shear.RULE,
                     highest_beam_rotation_rad=max((b["hinge_rotation_rad"] for b in beams), default=None)),
        missing=checked["missing_evidence"])
    if not save:
        return result
    atomic_json(folder / CHECKS, result)
    for stem, rows in (("Wall_Pier_Checks.csv", piers), ("Wall_Plane_Checks.csv", planes), (aci_wall_shear.FILE, aci), ("Coupling_Beam_Checks.csv", beams)):
        if rows:
            with (folder / stem).open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, rows[0])
                writer.writeheader()
                writer.writerows(rows)
    return result


def _count(rows):
    found = defaultdict(int)
    for row in rows:
        found[row["screen"]] += 1
    return dict(found)


def _pier_shells(payload, model_sha256):
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    return {p["id"]: p["source_shell_indices"] for p in node_derived_pier_layout(payload, model_sha256)["piers"]}


def hinge_plan(payload, basis, demand_path, root, limit_state):
    """Coupling-beam capacity and rotation limits behind the installed hinges.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan

    rows = lintel_beam_hinge_plan(payload, basis, with_demand=True, model_dir=root, limit_state=limit_state,
                                  support_case="PHYSICAL_32", demand_path=demand_path)
    return {k: {n: v[n] for n in ("story", "bay", "ln_m", "vn_kN", "vu_kN")} | {"table5": v["backbone"]["table5"]}
            for k, v in rows.items()}
