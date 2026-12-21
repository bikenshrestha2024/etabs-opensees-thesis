"""Stress change in every element and at every node: full gravity, NBC 105:2025 combinations and variants.

[REF docs/source/components/validation/stress_change.py.md]

Elastic first-order route on an assembled export, on the existing NBC combination engine
(components.nbc105.linear_foundation_combinations: staged model on the 32 physical supports, source load
patterns, ESM with +/-5 % eccentricity, MRSM with CQC, residual mass and the section 7.5 force scale, and
the section 3.6 combination schedule):

* Wall and floor shells (ShellMITC4): section resultants at the four Gauss points, extrapolated to the
  corners and turned to wall axes (vertical, horizontal in plane) or floor axes (global X, Y). Membrane
  stress N/t and face stresses N/t +/- 6M/t^2 with the true thickness of the source property. Under the
  rigid diaphragms the floor membrane stress is zero; floor results are then bending face stresses.
* Frames (beams, columns, braces, outrigger members): P/A plus the two bending terms at the four corners of
  each end (elastic, uncracked gross section).
* Wall piers: gross-section linear stress at the fibres of every floor cut (NBC Annex A section 5.3 basis).
* Nodes: the mean of the adjacent element corner values, and the jump (largest minus smallest) between
  them, which marks stress concentrations such as the corners of openings.

All sampled quantities are linear in the loads, so each one is combined by CQC by itself; MRSM results are
component envelopes, not concurrent. Earthquake load from the elastic NBC spectrum; no P-Delta; not
acceptance.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

STATUS = "ELASTIC_STRESS_CHANGE_SCREEN_NOT_ACCEPTANCE"
WALL_Q = ("v_mid", "h_mid", "vh_mid", "v_face_a", "v_face_b", "h_face_a", "h_face_b")
FLOOR_Q = ("x_mid", "y_mid", "xy_mid", "x_face_a", "x_face_b", "y_face_a", "y_face_b")
FRAME_Q = ("c1", "c2", "c3", "c4")
SHEAR_Q = {"vh_mid", "xy_mid"}
FAMILIES = ("wall", "floor", "frame")
_G = 1.0 / math.sqrt(3.0)
_NATURAL = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))


def _extrapolation():
    """Corner values from the 2x2 Gauss values of a bilinear field (Gauss point i nearest corner i)."""
    rows = []
    for xi, eta in _NATURAL:
        x, y = xi / _G, eta / _G
        rows.append([0.25 * (1 + x * a) * (1 + y * b) for a, b in _NATURAL])
    return np.asarray(rows)


EXTRAPOLATE = _extrapolation()


def shell_basis(xyz):
    """Local axes of ShellMITC4 (as computeBasis): e1 from the mid-side vectors, e2 orthogonalised, e3 = e1 x e2.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    x = np.asarray(xyz, dtype=float)
    v1 = 0.5 * (x[1] + x[2] - x[0] - x[3])
    v2 = 0.5 * (x[2] + x[3] - x[0] - x[1])
    v1 /= np.linalg.norm(v1)
    v2 -= v2.dot(v1) * v1
    v2 /= np.linalg.norm(v2)
    return v1, v2, np.cross(v1, v2)


def _canonical(vector):
    v = np.asarray(vector, dtype=float)
    v /= np.linalg.norm(v)
    return -v if v[int(np.argmax(abs(v)))] < 0 else v


def target_axes(xyz, category):
    """(a, b) axes a shell is reported on: walls (vertical, horizontal in plane), floors (X, Y).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    e1, e2, e3 = shell_basis(xyz)
    if category == "SHEAR WALL":
        z = np.array([0.0, 0.0, 1.0])
        h = np.cross(z, e3)
        if np.linalg.norm(h) < 1e-9:
            raise ValueError("A wall shell lies flat")
        return z, _canonical(h), (e1, e2)
    return np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]), (e1, e2)


def tensor_map(a, b, e1, e2):
    """3x3 map from local (S11, S22, S12) to (S_aa, S_bb, S_ab); the same for membrane forces and moments.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    t = np.array([[a @ e1, a @ e2], [b @ e1, b @ e2]])
    return np.array([
        [t[0, 0] ** 2, t[0, 1] ** 2, 2 * t[0, 0] * t[0, 1]],
        [t[1, 0] ** 2, t[1, 1] ** 2, 2 * t[1, 0] * t[1, 1]],
        [t[0, 0] * t[1, 0], t[0, 1] * t[1, 1], t[0, 0] * t[1, 1] + t[0, 1] * t[1, 0]],
    ])


def frame_extents(frame):
    """Half extents (c_y, c_z) along the local axes: from A and I for a solid rectangle, else physical size.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    p = frame["properties"]
    a, iy, iz = float(p["A"]), float(p["Iy"]), float(p["Iz"])
    w, d = float(frame["physical_width_m"]), float(frame["physical_depth_m"])
    if abs(a - w * d) <= 0.02 * a:
        return 0.5 * math.sqrt(12 * iz / a), 0.5 * math.sqrt(12 * iy / a)
    big, small = 0.5 * max(w, d), 0.5 * min(w, d)
    return (small, big) if iy >= iz else (big, small)


def corner_stress(section, a, iy, iz, cy, cz):
    """P/A + My z/Iy - Mz y/Iz (kPa) at the four corners (y, z) = (+,+), (+,-), (-,+), (-,-).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    p, my, mz = section[0], section[4], section[5]
    return [p / a + sz * my * cz / iy - sy * mz * cy / iz for sy, sz in ((1, 1), (1, -1), (-1, 1), (-1, -1))]


def cut_section(segments):
    """Area, centroid and second moments (about the centroid) of thin wall segments [(p0, p1, t)] in plan.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    area = sum(math.dist(p0[:2], p1[:2]) * t for p0, p1, t in segments)
    if area <= 0:
        raise ValueError("Cut has no area")
    cx = sum(math.dist(p0[:2], p1[:2]) * t * 0.5 * (p0[0] + p1[0]) for p0, p1, t in segments) / area
    cy = sum(math.dist(p0[:2], p1[:2]) * t * 0.5 * (p0[1] + p1[1]) for p0, p1, t in segments) / area
    ixx = iyy = ixy = 0.0
    for p0, p1, t in segments:
        length = math.dist(p0[:2], p1[:2])
        x0, y0, x1, y1 = p0[0] - cx, p0[1] - cy, p1[0] - cx, p1[1] - cy
        ixx += t * length * (y0 * y0 + y0 * y1 + y1 * y1) / 3
        iyy += t * length * (x0 * x0 + x0 * x1 + x1 * x1) / 3
        ixy += t * length * (2 * x0 * y0 + x0 * y1 + x1 * y0 + 2 * x1 * y1) / 6
        nx, ny = -(y1 - y0) / length, (x1 - x0) / length
        own = length * t ** 3 / 12
        ixx, iyy, ixy = ixx + own * ny * ny, iyy + own * nx * nx, ixy + own * nx * ny
    return dict(area=area, centre=(cx, cy), ixx=ixx, iyy=iyy, ixy=ixy)


def fibre_points(segments):
    """Outer-face fibre points: both ends of every segment, offset by half the thickness on each side.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    points = []
    for p0, p1, t in segments:
        length = math.dist(p0[:2], p1[:2])
        nx, ny = -(p1[1] - p0[1]) / length, (p1[0] - p0[0]) / length
        for p in (p0, p1):
            for s in (0.5, -0.5):
                points.append((p[0] + s * t * nx, p[1] + s * t * ny))
    return points


def fibre_coefficients(section, points):
    """Rows mapping the cut resultant (Fz, Mx, My) about the centroid to fibre stress (kPa).

    sigma = Fz/A + b x + c y with Mx = b Ixy + c Ixx and -My = b Iyy + c Ixy (tension positive).
    [REF docs/source/components/validation/stress_change.py.md]
    """
    ixx, iyy, ixy = section["ixx"], section["iyy"], section["ixy"]
    det = ixx * iyy - ixy * ixy
    cx, cy = section["centre"]
    rows = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        # b = (-My Ixx - Mx Ixy)/det ; c = (Mx Iyy + My Ixy)/det
        rows.append((1.0 / section["area"], (-ixy * dx + iyy * dy) / det, (-ixx * dx + ixy * dy) / det))
    return np.asarray(rows)


class Sampler:
    """Every stress quantity of the model as one flat, load-linear vector.

    [REF docs/source/components/validation/stress_change.py.md]
    """

    def __init__(self, ops, payload, element_map, *, include_floors=True, pier_cuts=None):
        self.ops = ops
        nodes = {int(k): v for k, v in payload["nodes"].items()}
        by_nodes = {tuple(sorted(int(n) for n in s["nodes"])): s for s in payload["shells"]}
        self.shells = {"wall": [], "floor": []}
        for key, tags in element_map.items():
            if not key.startswith("AREA:"):
                continue
            for tag in tags:
                enodes = [int(n) for n in ops.eleNodes(tag)]
                shell = by_nodes.get(tuple(sorted(enodes)))
                if len(enodes) != 4 or shell is None:
                    continue  # beam-hinge lintel members are not shells
                family = "wall" if shell["category"] == "SHEAR WALL" else "floor"
                if family == "floor" and (not include_floors or shell["category"] != "FLOOR"):
                    continue
                xyz = [nodes[n] for n in enodes]
                a, b, (e1, e2) = target_axes(xyz, shell["category"])
                self.shells[family].append(dict(
                    tag=int(tag), nodes=enodes, object=str(shell["object"]),
                    t=float(shell["properties"]["thickness"]), material=shell["properties"].get("material"),
                    map=tensor_map(a, b, e1, e2), centre=np.mean(xyz, axis=0)))
        for family in self.shells:
            self.shells[family].sort(key=lambda s: s["tag"])
        from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
        self.frames = []
        for tag, frame in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE):
            p = frame["properties"]
            cy, cz = frame_extents(frame)
            self.frames.append(dict(tag=tag, object=str(frame["object"]), category=frame["category"],
                                    section=p["section"], nodes=[int(n) for n in frame["nodes"]],
                                    a=float(p["A"]), iy=float(p["Iy"]), iz=float(p["Iz"]), cy=cy, cz=cz,
                                    centre=np.mean([nodes[int(n)] for n in frame["nodes"]], axis=0)))
        self.cuts = list(pier_cuts or [])
        self._layout()

    def _layout(self):
        sizes = dict(wall=(len(self.shells["wall"]), 4, len(WALL_Q)),
                     floor=(len(self.shells["floor"]), 4, len(FLOOR_Q)),
                     frame=(len(self.frames), 2, len(FRAME_Q)))
        self.node_index = {}
        self.node_maps = {}
        for family, items in (("wall", self.shells["wall"]), ("floor", self.shells["floor"])):
            order = sorted({n for s in items for n in s["nodes"]})
            self.node_index[family] = order
            pos = {n: i for i, n in enumerate(order)}
            flat = np.asarray([pos[n] for s in items for n in s["nodes"]], dtype=int)
            counts = np.bincount(flat, minlength=len(order)) if len(order) else np.zeros(0)
            self.node_maps[family] = (flat, counts)
            sizes[family + "_node"] = (len(order), sizes[family][2])
        sizes["fibre"] = (sum(len(c["coefficients"]) for c in self.cuts),)
        self.shapes = sizes
        self.offsets, start = {}, 0
        for key, shape in sizes.items():
            n = int(np.prod(shape))
            self.offsets[key] = (start, start + n)
            start += n
        self.size = start

    def _shell_values(self, family):
        items = self.shells[family]
        if not items:
            return np.zeros((0, 4, len(WALL_Q if family == "wall" else FLOOR_Q)))
        gp = np.asarray([self.ops.eleResponse(s["tag"], "stresses") for s in items], dtype=float)
        if gp.shape != (len(items), 32) or not np.isfinite(gp).all():
            raise ValueError(f"OpenSees did not return 4 x 8 finite shell resultants for every {family} shell")
        corners = np.einsum("cg,egk->eck", EXTRAPOLATE, gp.reshape(len(items), 4, 8))
        maps = np.asarray([s["map"] for s in items])
        thick = np.asarray([s["t"] for s in items])[:, None]
        n = np.einsum("eij,ecj->eci", maps, corners[:, :, 0:3]) / thick[:, :, None]
        m = np.einsum("eij,ecj->eci", maps, corners[:, :, 3:6]) * 6.0 / (thick[:, :, None] ** 2)
        out = np.stack([n[..., 0], n[..., 1], n[..., 2], n[..., 0] + m[..., 0], n[..., 0] - m[..., 0],
                        n[..., 1] + m[..., 1], n[..., 1] - m[..., 1]], axis=-1)
        return out / 1000.0

    def _frame_values(self):
        out = np.zeros((len(self.frames), 2, 4))
        for i, f in enumerate(self.frames):
            v = np.asarray(self.ops.eleResponse(f["tag"], "localForce"), dtype=float)
            if v.shape != (12,) or not np.isfinite(v).all():
                raise ValueError(f"Frame element {f['tag']} did not return 12 finite local end actions")
            for end, section in ((0, -v[:6]), (1, v[6:])):
                out[i, end] = corner_stress(section, f["a"], f["iy"], f["iz"], f["cy"], f["cz"])
        return out / 1000.0

    def _fibre_values(self):
        from components.validation.coupled_wall import _resultant
        values = []
        for cut in self.cuts:
            force, moment = _resultant(self.ops, cut["items"], cut["centre3"], cut["coords"])
            values.append(cut["coefficients"] @ np.array([force[2], moment[0], moment[1]]) / 1000.0)
        return np.concatenate(values) if values else np.zeros(0)

    def nodal(self, family, corners):
        """Mean of the adjacent corner values at every node (linear)."""
        flat, counts = self.node_maps[family]
        q = corners.shape[-1]
        total = np.zeros((len(counts), q))
        np.add.at(total, flat, corners.reshape(-1, q))
        return total / np.maximum(counts, 1)[:, None]

    def jump(self, family, corners):
        """Largest minus smallest adjacent corner value at every node (concurrent states only)."""
        flat, counts = self.node_maps[family]
        q = corners.shape[-1]
        hi = np.full((len(counts), q), -np.inf)
        lo = np.full((len(counts), q), np.inf)
        np.maximum.at(hi, flat, corners.reshape(-1, q))
        np.minimum.at(lo, flat, corners.reshape(-1, q))
        return np.where(counts[:, None] > 0, hi - lo, 0.0)

    def __call__(self):
        """Sample the current state. Forces the element resisting forces (and shell resultants) to update."""
        self.ops.reactions()
        wall, floor = self._shell_values("wall"), self._shell_values("floor")
        parts = dict(wall=wall, floor=floor, frame=self._frame_values(),
                     wall_node=self.nodal("wall", wall), floor_node=self.nodal("floor", floor),
                     fibre=self._fibre_values())
        return np.concatenate([parts[k].ravel() for k in self.shapes])

    def unpack(self, vector):
        """Split a flat vector into the named, shaped blocks."""
        return {k: np.asarray(vector[a:b]).reshape(self.shapes[k]) for k, (a, b) in self.offsets.items()}


def pier_cuts(ops, payload, element_map, coords, sets=None, plan=None):
    """Gross-section fibre maps of every pier at every floor cut, reusing the coupled-wall geometry.

    [REF NBC105-2025 Annex A §5.3, printed p.78] [REF docs/source/components/validation/coupled_wall.py.md]
    """
    from components.validation.coupled_wall import cut_plan, fck_from_material, geometry
    geo = geometry(payload, sets, plan)
    nodes = {t: [int(n) for n in ops.eleNodes(t)] for key, tags in element_map.items() if key.startswith("AREA:")
             for t in tags}
    plan = cut_plan(geo, element_map, nodes, shell_lintels=False)
    by_nodes = {tuple(sorted(int(n) for n in s["nodes"])): s for s in payload["shells"]}
    cuts = []
    for pier, rows in plan.items():
        for level, row in enumerate(rows):
            segments, grades = [], set()
            for tag, cut_nodes in row["items"]:
                shell = by_nodes[tuple(sorted(nodes[tag]))]
                grades.add(shell["properties"].get("material"))
                a, b = (coords[int(n)] for n in cut_nodes)
                segments.append((a, b, float(shell["properties"]["thickness"])))
            section = cut_section(segments)
            points = fibre_points(segments)
            centre3 = [section["centre"][0], section["centre"][1], geo["levels"][level]]
            fck = [fck_from_material(g) for g in grades]
            cuts.append(dict(pier=pier, level=level, z=geo["levels"][level], items=row["items"], centre3=centre3,
                             coords=geo["coords"], section=section, points=points,
                             wall_length_m=sum(math.dist(p0[:2], p1[:2]) for p0, p1, _ in segments),
                             coefficients=fibre_coefficients(section, points),
                             fck_mpa=min(f for f in fck if f) if any(fck) else None,
                             grades=sorted(g for g in grades if g)))
    return cuts


def full_gravity_factors(payload, config):
    """1.0 on every dead and live source pattern: the project's full gravity case GRAVITY_1.0D_1.0L.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md] Not the seismic weight (NBC Table 5-1).
    """
    from components.nbc105.linear_combination_schedule import _patterns
    patterns = _patterns(payload["unfactored_patterns"], config, {})
    factors = {name: 1.0 for name, category in patterns.items()
               if category == "DEAD" or category in ("STORAGE_LIVE", "OTHER_LIVE", "ROOF_LIVE")}
    if not any(c == "DEAD" for c in patterns.values()):
        raise ValueError("No dead-load source pattern: full gravity cannot be formed")
    return factors


def _key(factors):
    return tuple(sorted(factors.items()))


def combine_states(rows, gravity, esm, mrsm, full_key):
    """Envelopes and changes of every quantity over the NBC section 3.6 combinations.

    gravity: {key: vector}; esm: {(axis, ecc): vector}; mrsm: {(axis, ecc): CQC vector (scaled)}.
    Returns {name: vector}. ESM rows are concurrent and give jumps; MRSM rows are component envelopes.
    [REF NBC105-2025 §3.6] [REF docs/source/components/validation/stress_change.py.md]
    """
    from components.nbc105.linear_foundation_combinations import _signed_response_terms
    out = dict(gravity_full=gravity[full_key])
    concurrent = {}
    for method, basis in (("ESM", esm), ("MRSM", mrsm)):
        if not basis:
            continue
        hi = lo = e_hi = e_lo = None
        for row in rows:
            if row["method"] != method or row["status"] != "REQUIRES_RESPONSE_BASIS":
                continue
            g = gravity[_key(row["load_pattern_factors"])]
            if method == "ESM":
                e = sum(f * esm[(axis, ecc)] for axis, f, ecc in _signed_response_terms(row))
                top = bottom = g + e
                e_top = e_bottom = e
                concurrent[row["case"]] = top
            else:
                e = sum(abs(f) * mrsm[(axis, ecc)] for axis, f, ecc in _signed_response_terms(row))
                top, bottom, e_top, e_bottom = g + e, g - e, e, -e
            hi = top if hi is None else np.maximum(hi, top)
            lo = bottom if lo is None else np.minimum(lo, bottom)
            e_hi = e_top if e_hi is None else np.maximum(e_hi, e_top)
            e_lo = e_bottom if e_lo is None else np.minimum(e_lo, e_bottom)
        if hi is None:
            continue
        m = method.lower()
        out.update({f"{m}_max": hi, f"{m}_min": lo, f"{m}_eq_max": e_hi, f"{m}_eq_min": e_lo})
    return out, concurrent


def solve(case, *, state="ULS", modes=30, include_floors=True, esm_only=False, scratch_dir=None):
    """Run the staged first-order model and return the sampler and the named state vectors.

    [REF NBC105-2025 §§3.6, 6, 7] [REF docs/source/components/validation/stress_change.py.md]
    """
    import openseespy.opensees as ops
    from tempfile import TemporaryDirectory

    from components.equivalent_static.calculation_and_gui import read_story_csv
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.nbc105.linear_combination_schedule import build_schedule
    from components.nbc105 import linear_foundation_combinations as lfc
    from components.nonlinear_time_history.source_model_handoff import source_file_fingerprints
    from components.shared.file_hashing import sha256_file

    fingerprint = source_file_fingerprints(case.root)
    config = json.loads(case.config_path.read_bytes())
    site, wall = lfc._site_inputs(case, state)
    ledger = require_unlinked_export_path(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    story_sha = sha256_file(ledger)
    stories = read_story_csv(ledger)
    rows = build_schedule(case.payload, config, state=state, zoning=site["Z"],
                          model_sha256=case.model_sha256, model_config_sha256=case.config_sha256)
    if any(r["status"] in ("REVIEW_LATERAL_SYSTEM", "REVIEW_SOURCE_PATTERNS", "MISSING_DEAD_LOAD") for r in rows):
        raise ValueError("Resolve the source load and lateral-system mappings before solving.")
    groups = sorted(case.payload["diaphragms"], key=lambda g: g["master_xyz"][2])
    if [int(r["master_node_tag"]) for r in stories] != [int(g["master_tag"]) for g in groups]:
        raise ValueError("The seismic weight ledger does not match the ordered diaphragm masters.")
    widths = lfc._floor_geometry(case.payload, groups)
    full = full_gravity_factors(case.payload, config)
    with TemporaryDirectory(dir=scratch_dir) as tmp:
        map_path = Path(tmp) / "element_map.json"
        with lfc.first_order_model(case, state, fingerprint, element_map_output=map_path) as (
                assembled, supports, mesh, coords):
            element_map = json.loads(map_path.read_text(encoding="utf-8"))
            cuts = pier_cuts(ops, case.payload, element_map, coords)
            sampler = Sampler(ops, case.payload, element_map, include_floors=include_floors, pier_cuts=cuts)
            gravity = {}
            for key in {_key(full), *(_key(r["load_pattern_factors"]) for r in rows
                                      if r["status"] in ("STATIC_LOADS_BOUND", "REQUIRES_RESPONSE_BASIS"))}:
                lfc._solve_static(ops, supports, coords, lfc._vectors(case.payload, dict(key)))
                gravity[key] = sampler()
            esm, esm_axes = lfc._esm_basis(ops, supports, coords, stories, widths, site, wall, state, sampler)
            esm = {k: v[2] for k, v in esm.items()}
            mrsm, info = {}, None
            if not esm_only:
                _, info, mrsm = lfc._mrsm_basis(ops, supports, coords, stories, widths, site, esm_axes, state,
                                                modes, sampler)
            if source_file_fingerprints(case.root) != fingerprint or sha256_file(ledger) != story_sha:
                raise ValueError("The selected export changed while solving.")
            states, concurrent = combine_states(rows, gravity, esm, mrsm, _key(full))
            meta = dict(supports=supports, wall_mesh_points=list(mesh), esm_axes=esm_axes, modal=info, site=site,
                        full_gravity_factors=full, schedule=[{k: r[k] for k in ("case", "method", "status")}
                                                            for r in rows],
                        stiffness_basis=assembled.get("stiffness_basis"), model_sha256=case.model_sha256,
                        coords=coords, floor_levels_z=floor_levels(coords, supports, groups))
    return sampler, states, concurrent, meta


# ----------------------------------------------------------------------------------------------- results
def _normal(family):
    names = {"wall": WALL_Q, "floor": FLOOR_Q, "frame": FRAME_Q}[family]
    return [i for i, q in enumerate(names) if q not in SHEAR_Q], [i for i, q in enumerate(names) if q in SHEAR_Q]


def floor_levels(coords, supports, groups):
    """Storey boundaries: the support level, then each rigid-diaphragm master level, ascending.

    Wall-mesh nodes between floors are not levels, so storeys are counted from the diaphragms only.
    [REF docs/source/components/validation/stress_change.py.md]
    """
    base = min(float(coords[int(n)][2]) for n in supports)
    return sorted({round(base, 6), *(round(float(g["master_xyz"][2]), 6) for g in groups)})


def layout(sampler, coords, levels_z=None):
    """Identity and position of every element, node and fibre, for tables and for matching variants.

    ``levels_z`` are the storey boundaries (see ``floor_levels``); without them every distinct node
    height counts as a level, which only suits a model with no intermediate wall-mesh nodes.
    [REF docs/source/components/validation/stress_change.py.md]
    """
    zs = sorted(levels_z) if levels_z else sorted({round(float(c[2]), 6) for c in coords.values()})
    out = {}
    for family in ("wall", "floor"):
        out[family] = [dict(tag=s["tag"], object=s["object"], kind="SHEAR WALL" if family == "wall" else "FLOOR",
                            section=s["material"], nodes=s["nodes"], centre=[float(x) for x in s["centre"]])
                       for s in sampler.shells[family]]
        out[family + "_node"] = [dict(node=int(n), xyz=[float(x) for x in coords[n]])
                                 for n in sampler.node_index[family]]
    out["frame"] = [dict(tag=f["tag"], object=f["object"], kind=f["category"], section=f["section"],
                         nodes=f["nodes"], centre=[float(x) for x in f["centre"]]) for f in sampler.frames]
    out["fibre"] = [dict(pier=c["pier"], level=c["level"], z=c["z"], point=i, xy=list(p), fck_mpa=c["fck_mpa"],
                         wall_length_m=c["wall_length_m"]) for c in sampler.cuts for i, p in enumerate(c["points"])]
    out["levels_z"] = zs
    return out


def _states(sampler, states):
    return {name: sampler.unpack(v) for name, v in states.items()}


def node_metrics(sampler, states, concurrent):
    """Per wall/floor node: earthquake change, change from full gravity, and jumps between adjacent elements.

    eq_change: largest |earthquake-only stress| over the normal quantities (MRSM if run, else ESM).
    jump_gravity / jump_eq: largest difference between adjacent element corner values at the node, under
    full gravity and over the concurrent ESM combinations (stress concentration; not defined for MRSM).
    [REF docs/source/components/validation/stress_change.py.md]
    """
    u = _states(sampler, states)
    eq = "mrsm" if "mrsm_eq_max" in states else "esm"
    out = {}
    for family in ("wall", "floor"):
        normal, shear = _normal(family)
        node = family + "_node"
        g = u["gravity_full"][node]
        e = np.maximum(abs(u[f"{eq}_eq_max"][node]), abs(u[f"{eq}_eq_min"][node]))
        env_max = np.maximum.reduce([u[f"{m}_max"][node] for m in ("esm", "mrsm") if f"{m}_max" in u])
        env_min = np.minimum.reduce([u[f"{m}_min"][node] for m in ("esm", "mrsm") if f"{m}_min" in u])
        jump_g = sampler.jump(family, u["gravity_full"][family])
        jump_e = np.zeros_like(jump_g)
        for vector in concurrent.values():
            jump_e = np.maximum(jump_e, sampler.jump(family, sampler.unpack(vector)[family]))
        out[family] = dict(
            gravity_min=g[:, normal].min(axis=1), gravity_max=g[:, normal].max(axis=1),
            env_min=env_min[:, normal].min(axis=1), env_max=env_max[:, normal].max(axis=1),
            eq_change=e[:, normal].max(axis=1), eq_shear=e[:, shear].max(axis=1),
            change_from_gravity=np.maximum(abs(env_max - g), abs(env_min - g))[:, normal].max(axis=1),
            jump_gravity=jump_g[:, normal].max(axis=1), jump_eq=jump_e[:, normal].max(axis=1),
            eq_basis=eq.upper())
    return out


def element_metrics(sampler, states):
    """Per element (walls, floors, frames): extreme normal stress per state and the earthquake change.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    u = _states(sampler, states)
    eq = "mrsm" if "mrsm_eq_max" in states else "esm"
    out = {}
    for family in FAMILIES:
        normal, shear = _normal(family)

        def ext(name, fn):
            block = u[name][family][..., normal]
            return fn(block.reshape(len(block), -1), axis=1)
        e = np.maximum(abs(u[f"{eq}_eq_max"][family]), abs(u[f"{eq}_eq_min"][family]))
        rows = dict(gravity_min=ext("gravity_full", np.min), gravity_max=ext("gravity_full", np.max),
                    eq_change=e[..., normal].reshape(len(e), -1).max(axis=1))
        for m in ("esm", "mrsm"):
            if f"{m}_max" in u:
                rows[f"{m}_min"], rows[f"{m}_max"] = ext(f"{m}_min", np.min), ext(f"{m}_max", np.max)
        if shear:
            g = abs(u["gravity_full"][family][..., shear]).reshape(len(e), -1).max(axis=1)
            rows["gravity_shear"] = g
            rows["eq_shear"] = e[..., shear].reshape(len(e), -1).max(axis=1)
        out[family] = rows
    return out


def classify(gravity_min, gravity_max, env_min, env_max, tol=0.05):
    """REVERSAL_TO_TENSION, REVERSAL_TO_COMPRESSION or empty (tolerance in MPa).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    if gravity_max <= tol and env_max > tol:
        return "COMPRESSION_TO_TENSION"
    if gravity_min >= -tol and env_min < -tol:
        return "TENSION_TO_COMPRESSION"
    return ""


def pier_rows(sampler, states):
    """Gross-section extreme fibre stress of every pier cut and the NBC Annex A section 5.3 screen.

    [REF NBC105-2025 Annex A §5.3, printed p.78]
    """
    from components.nbc105.annex_a_rc_detailing import rc_wall_boundary_element_requirement
    u = _states(sampler, states)
    rows, start = [], 0
    for cut in sampler.cuts:
        n = len(cut["points"])
        sl = slice(start, start + n)
        start += n
        row = dict(pier=cut["pier"], level=cut["level"], z_m=cut["z"], fck_mpa=cut["fck_mpa"],
                   area_m2=cut["section"]["area"], gravity_min_mpa=float(u["gravity_full"]["fibre"][sl].min()),
                   gravity_max_mpa=float(u["gravity_full"]["fibre"][sl].max()))
        for m in ("esm", "mrsm"):
            if f"{m}_min" not in u:
                continue
            low, high = float(u[f"{m}_min"]["fibre"][sl].min()), float(u[f"{m}_max"]["fibre"][sl].max())
            row[f"{m}_min_mpa"], row[f"{m}_max_mpa"] = low, high
            row[f"{m}_eq_change_mpa"] = float(np.maximum(abs(u[f"{m}_eq_max"]["fibre"][sl]),
                                                         abs(u[f"{m}_eq_min"]["fibre"][sl])).max())
            if cut["fck_mpa"]:
                check = rc_wall_boundary_element_requirement(
                    fck_mpa=cut["fck_mpa"], extreme_compression_mpa=max(0.0, -low),
                    wall_length_mm=1000 * cut["wall_length_m"])
                row[f"{m}_boundary_required"] = check["boundary_required"]
                row[f"{m}_may_discontinue"] = check["may_discontinue"]
                row["trigger_mpa"] = check["stress_trigger_mpa"]
            row[f"{m}_tension"] = high > 0
        rows.append(row)
    return rows


def storey_of(z, levels_z):
    """Storey number of a point: 1 between the base and the first floor.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    from bisect import bisect_left
    return max(1, bisect_left(levels_z, z - 1e-6))


def coordinate_key(xyz, digits=3):
    """Rounded coordinates (mm) used to match nodes and elements between variants.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    return tuple(round(float(x), digits) for x in xyz)


def match_variant(base, variant):
    """Pair nodes and elements of two runs by position. Returns {family: [(i_base, i_variant)]}.

    Nodes by coordinates; shells and frames by the sorted coordinates of their nodes. Items only in one run
    (e.g. outrigger members) are counted, not paired.
    [REF docs/source/components/validation/stress_change.py.md]
    """
    pairs, unmatched = {}, {}
    for family in ("wall_node", "floor_node"):
        a = {coordinate_key(r["xyz"]): i for i, r in enumerate(base["layout"][family])}
        b = {coordinate_key(r["xyz"]): i for i, r in enumerate(variant["layout"][family])}
        pairs[family] = [(a[k], b[k]) for k in a if k in b]
        unmatched[family] = (len(a) - len(pairs[family]), len(b) - len(pairs[family]))
    for family in FAMILIES:
        def keys(run):
            coords = run["coords"]
            return {tuple(sorted(coordinate_key(coords[str(n)]) for n in r["nodes"])): i
                    for i, r in enumerate(run["layout"][family])}
        a, b = keys(base), keys(variant)
        pairs[family] = [(a[k], b[k]) for k in a if k in b]
        unmatched[family] = (len(a) - len(pairs[family]), len(b) - len(pairs[family]))
    return pairs, unmatched


def run_export(folder, *, modes=30, include_floors=True, esm_only=False, scratch_dir=None):
    """Solve one export and return everything the report and a later variant comparison need.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    from components.model.input_identity import input_identity
    from components.ui.opensees_studio_case import load_case
    case = load_case(folder)
    identity = input_identity(case.payload)
    sampler, states, concurrent, meta = solve(case, modes=modes, include_floors=include_floors,
                                              esm_only=esm_only, scratch_dir=scratch_dir)
    if input_identity(load_case(folder).payload) != identity:
        raise ValueError("The export changed while solving")
    coords = meta.pop("coords")
    return assemble_run(str(Path(folder).resolve()), identity, meta, coords, sampler, states, concurrent)


def assemble_run(export, identity, meta, coords, sampler, states, concurrent):
    """Bundle the layout, state vectors and all metrics of one solved model.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    coords = {str(k): [float(x) for x in v] for k, v in coords.items()}
    lay = layout(sampler, {int(k): v for k, v in coords.items()}, meta.get("floor_levels_z"))
    return dict(export=export, identity=identity, meta=meta, coords=coords, layout=lay,
                shapes={k: list(v) for k, v in sampler.shapes.items()}, states=states,
                nodes=node_metrics(sampler, states, concurrent), elements=element_metrics(sampler, states),
                piers=pier_rows(sampler, states), concurrent_cases=sorted(concurrent), status=STATUS)


def save_run(run, folder):
    """Write a run as JSON (identity, layout, metrics lists) plus NPZ (state vectors).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(folder / "Stress_Change_States.npz", **run["states"])
    body = {k: v for k, v in run.items() if k != "states"}
    (folder / "Stress_Change_Run.json").write_text(json.dumps(plain(body)), encoding="utf-8")
    return folder


def plain(value):
    """JSON-ready copy: arrays to lists, NumPy scalars to Python, tuples and keys kept readable.

    [REF docs/source/components/validation/stress_change.py.md]
    """
    if isinstance(value, dict):
        return {str(k) if not isinstance(k, tuple) else "|".join(map(str, k)): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def load_run(folder):
    """Read a saved run back (metrics as arrays).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    folder = Path(folder)
    run = json.loads((folder / "Stress_Change_Run.json").read_text(encoding="utf-8"))
    for group in ("nodes", "elements"):
        for family, metrics in run[group].items():
            run[group][family] = {k: (np.asarray(v) if isinstance(v, list) else v) for k, v in metrics.items()}
    with np.load(folder / "Stress_Change_States.npz") as data:
        run["states"] = {k: data[k] for k in data.files}
    return run


def compare_runs(base, variant):
    """Differences of every matched node and element metric: variant minus baseline (MPa).

    [REF docs/source/components/validation/stress_change.py.md]
    """
    pairs, unmatched = match_variant(base, variant)
    out = dict(unmatched=unmatched, families={})
    for family in ("wall", "floor"):
        idx = pairs[family + "_node"]
        a, b = base["nodes"][family], variant["nodes"][family]
        keys = [k for k in ("gravity_min", "env_min", "env_max", "eq_change", "jump_gravity") if k in a and k in b]
        out["families"][family + "_node"] = dict(
            pairs=idx, **{k: np.asarray([b[k][j] - a[k][i] for i, j in idx]) for k in keys})
    for family in FAMILIES:
        idx = pairs[family]
        a, b = base["elements"][family], variant["elements"][family]
        keys = [k for k in ("gravity_min", "gravity_max", "eq_change") if k in a and k in b]
        out["families"][family] = dict(pairs=idx, **{k: np.asarray([b[k][j] - a[k][i] for i, j in idx])
                                                     for k in keys})
    return out
