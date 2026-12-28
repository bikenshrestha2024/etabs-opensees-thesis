"""Section forces of wall piers and coupling beams from the shell nodal forces.

[REF docs/source/components/nbc105/wall_section_actions.py.md]
Every value is a linear sum of element nodal forces at one instant or one mode, so it can be
superposed or combined by CQC like a frame end force.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

WALL_COMPONENTS = ("P_kN", "V_in_kN", "V_out_kN", "T_kNm", "M_in_kNm", "M_out_kNm")
TOL = 1e-6


def _terms(axis, sign, arm, vertical_cut):
    """Rows (component, local dof, factor) for one node. ``arm`` is its distance from the section centre in m."""
    s, out = axis, 1 - axis
    turn = -1. if axis == 0 else 1.             # moment about the wall normal, positive for compression at the +s end
    if not vertical_cut:
        return [(0, 2, -sign), (1, s, sign), (2, out, sign), (3, 5, sign), (3, out, sign * arm * -turn),
                (4, 2, sign * arm), (4, 3 + out, sign * turn), (5, 3 + s, sign)]
    # Coupling beam: hogging (tension at the top) is negative.
    return [(0, s, -sign), (1, 2, sign), (2, out, sign), (3, 3 + s, sign), (4, s, sign * arm),
            (4, 3 + out, -sign * turn), (5, 5, sign)]


def wall_elements(ops, payload, element_map, *, lines=None):
    """Solver tags of each source wall shell. A shell split by the wall-edge plan keeps both of its parts.

    A coupling beam made of beam elements has no shell in the model. It goes to ``lines`` when that is given
    and is left out of the result.

    [REF docs/source/components/nbc105/wall_section_actions.py.md]
    """
    owned = defaultdict(list)
    for index, shell in enumerate(payload["shells"]):
        owned[str(shell["object"])].append(index)
    found = {}
    for name, indices in owned.items():
        if payload["shells"][indices[0]]["category"] != "SHEAR WALL":
            continue
        tags = element_map.get("AREA:" + name, [])
        if hasattr(ops, "eleType"):
            spans = [t for t in tags if ops.eleType(t) == "ElasticTimoshenkoBeam3d"]
            if spans:
                if len(spans) != 2 or any(ops.eleType(t).startswith("Shell") for t in tags):
                    raise ValueError(f"Mixed or incomplete beam replacement at {name}")
                if lines is not None:
                    lines[name] = spans
                continue
        if len(tags) < len(indices):
            raise ValueError(f"Wall {name} is not modelled with shell elements.")
        found.update((index, [tag]) for index, tag in zip(indices, tags))
        for tag in tags[len(indices):]:
            middle = np.mean([ops.nodeCoord(int(n)) for n in ops.eleNodes(tag)], axis=0)
            host = [i for i in indices if all(
                min(v) - TOL <= m <= max(v) + TOL for m, v in
                zip(middle, zip(*(payload["nodes"][str(n)] for n in payload["shells"][i]["nodes"]))))]
            if len(host) != 1:
                raise ValueError(f"Wall part {tag} lies in {len(host)} source shells.")
            found[host[0]].append(tag)
    return found


def beam_faces(ops, axis, ends):
    """Read signed global I/J forces at the two wall faces before CQC.

    [REF docs/source/components/nbc105/wall_section_actions.py.md]
    """
    result = np.zeros(12)
    for half, (tag, end) in enumerate(ends):
        raw = np.asarray(ops.eleForce(tag), dtype=float)
        if raw.shape != (12,) or not np.isfinite(raw).all() or end not in (0, 1):
            raise ValueError(f"Invalid explicit coupling beam response at {tag}")
        for component, dof, factor in _terms(axis, 1 if half == 0 else -1, 0., True):
            result[6*half + component] += factor * raw[6*end + dof]
    return result


class WallSections:
    """Horizontal cuts of every pier element row and vertical cuts at both ends of every coupling beam.

    [REF docs/source/components/nbc105/wall_section_actions.py.md]
    """

    def __init__(self, ops, payload, model_sha256, element_map):
        from scipy.sparse import csr_matrix
        from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

        layout = node_derived_pier_layout(payload, model_sha256)
        lines = {}
        tags, shells = wall_elements(ops, payload, element_map, lines=lines), payload["shells"]
        self.line_faces = []
        ends_of = {tag: [int(n) for n in ops.eleNodes(tag)] for parts in tags.values() for tag in parts}
        place = {n: np.asarray(ops.nodeCoord(n)) for nodes in ends_of.values() for n in nodes}
        xyz = {n: np.asarray(v, dtype=float) for n, v in payload["nodes"].items()}
        self.cuts, entries, used = [], [], {}

        def add(indices, axis, centre, faces, cut, vertical):
            row = len(self.cuts)
            if vertical and lines:
                owner, = {str(shells[i]["object"]) for i in indices}
                # The physical end resultants already include section moments.
                # Exclude the midspan spring, rigid arms and embedded jamb ties.
                ends = []
                for level, sign in faces:
                    matched = [(t, j) for t in lines[owner] for j, n in enumerate(ops.eleNodes(t))
                               if abs(ops.nodeCoord(n)[axis] - level) <= TOL
                               and abs(ops.nodeCoord(n)[2] - centre) <= TOL]
                    if len(matched) != 1:
                        raise ValueError(f"Missing or duplicate beam face at {owner}")
                    ends.append(matched[0])
                if len({t for t, _ in ends}) != 2:
                    raise ValueError("Both cuts are on the same beam half")
                self.line_faces.append((row, axis, ends))
                self.cuts.append(cut)
                return
            along = 2 if vertical else axis
            for half, (level, sign) in enumerate(faces):
                found = 0
                for tag in (tag for index in indices for tag in tags[index]):
                    column = used.setdefault(tag, len(used))
                    for k, node in enumerate(ends_of[tag]):
                        point = place[node]
                        if abs(point[axis if vertical else 2] - level) > TOL:
                            continue
                        found += 1
                        entries.extend((12 * row + 6 * half + c, 24 * column + 6 * k + dof, factor) for c, dof, factor in
                                       _terms(axis, sign, point[along] - centre, vertical))
                if not found:
                    raise ValueError(f"{cut['member']} has no nodes on one section face.")
            self.cuts.append(cut)

        for pier in layout["piers"]:
            axis = 0 if pier["id"].startswith("X") else 1
            ends = pier["start_xy_m"][axis], pier["end_xy_m"][axis]
            rows = defaultdict(list)
            for index in pier["source_shell_indices"]:
                z = [xyz[str(n)][2] for n in shells[index]["nodes"]]
                rows[round(min(z), 6), round(max(z), 6)].append(index)
            for (low, high), indices in sorted(rows.items()):
                add(indices, axis, sum(ends) / 2, ((low, 1.), (high, -1.)), dict(
                    member=pier["id"], kind="PIER", axis=axis, plane_m=pier["start_xy_m"][1 - axis], ends_m=ends, z_low_m=low, z_high_m=high, length_m=abs(ends[1] - ends[0]),
                    thickness_m=shells[indices[0]]["properties"]["thickness"],
                    material=shells[indices[0]]["properties"]["material"]), False)
        for opening in layout["openings"]:
            axis = 0 if opening["id"].startswith("X") else 1
            indices = opening["header_shell_indices"]
            points = np.array([xyz[str(n)] for i in indices for n in shells[i]["nodes"]])
            (left, right), (low, high) = ((points[:, k].min(), points[:, k].max()) for k in (axis, 2))
            add(indices, axis, (low + high) / 2, ((left, 1.), (right, -1.)), dict(
                member=opening["id"], kind="COUPLING_BEAM", axis=axis, plane_m=float(points[0, 1 - axis]),
                ends_m=(float(left), float(right)), z_low_m=float(low), z_high_m=float(high),
                length_m=float(right - left), thickness_m=shells[indices[0]]["properties"]["thickness"],
                material=shells[indices[0]]["properties"]["material"]), True)
        if len(self.line_faces) != len(lines):
            raise ValueError("Incomplete coupling beam face register")
        self.tags = list(used)
        self.links = self._corner_links(ops, entries, 24 * len(self.tags))
        r, c, v = np.array(entries, dtype=float).reshape(-1, 3).T
        self.map = csr_matrix((v, (r.astype(int), c.astype(int))), shape=(12 * len(self.cuts), 24 * len(self.tags) + 30 * len(self.links)))

    def _corner_links(self, ops, entries, offset):
        """Add the wall-corner connectors to the pier cuts that they cross.

        A connector ties the mid-height corner node of one wall to nodes of the storey edges above and below.
        Its horizontal force belongs to the wall in that plane. Its vertical force follows the edge of the
        crossing wall, whose own shells span the full storey.
        """
        from components.model.lintel_beam_hinge import RIGID_LINK_TAG_BASE, RIGID_LINK_TAG_END
        links = [tag for tag in ops.getEleTags() if len(ops.eleNodes(tag)) == 5
                 and not RIGID_LINK_TAG_BASE <= tag < RIGID_LINK_TAG_END]
        for number, tag in enumerate(links):
            nodes = [int(n) for n in ops.eleNodes(tag)]
            place = np.array([ops.nodeCoord(n) for n in nodes])
            corner = place[0]
            piers = [(row, cut) for row, cut in enumerate(self.cuts) if cut["kind"] == "PIER"
                     and abs(corner[1 - cut["axis"]] - cut["plane_m"]) <= TOL
                     and min(abs(corner[cut["axis"]] - end) for end in cut["ends_m"]) <= TOL
                     and cut["z_low_m"] < place[:, 2].max() - TOL and cut["z_high_m"] > place[:, 2].min() + TOL]
            # The wall whose own rows stop at the constrained node hands its corner force to the other wall.
            stopped = {cut["axis"] for _, cut in piers if min(abs(cut[k] - corner[2]) for k in ("z_low_m", "z_high_m")) <= TOL}
            if len({cut["axis"] for _, cut in piers}) != 2 or len(stopped) != 1:
                raise ValueError(f"Corner connector {tag} does not join two wall piers.")
            for row, cut in piers:
                axis, centre = cut["axis"], sum(cut["ends_m"]) / 2
                for half, (level, sign) in enumerate(((cut["z_low_m"], 1.), (cut["z_high_m"], -1.))):
                    beyond = sign * (place[:, 2] - level) <= TOL
                    if beyond.all():
                        continue
                    for k in np.flatnonzero(beyond):
                        column, base = offset + 30 * number + 6 * k, 12 * row + 6 * half
                        entries += [(base + 1, column + axis, sign), (base + 4, column + axis, -sign * (place[k, 2] - level))]
                        if axis not in stopped:
                            entries += [(base, column + 2, -sign), (base + 4, column + 2, sign * (place[k, axis] - centre))]
        return links

    def sample(self, ops):
        """One row per cut: six actions at the first face, then six at the second, in kN and m."""
        forces = np.asarray([ops.eleResponse(tag, "forces") for tag in self.tags], dtype=float)
        if self.tags and (forces.shape != (len(self.tags), 24) or not np.isfinite(forces).all()):
            raise ValueError("OpenSees did not return finite nodal forces for every wall shell.")
        links = np.asarray([ops.eleResponse(tag, "force") for tag in self.links], dtype=float)
        if self.links and (links.shape != (len(self.links), 30) or not np.isfinite(links).all()):
            raise ValueError("A corner connector did not return 30 finite force terms.")
        result = (self.map @ np.concatenate([forces.ravel(), links.ravel()])).reshape(len(self.cuts), 12)
        for row, axis, ends in self.line_faces:
            result[row] = beam_faces(ops, axis, ends)
        return result

    def rows(self, combination, actions, envelopes=None):
        """Table rows of one combination. [REF docs/source/components/nbc105/wall_section_actions.py.md]"""
        scope = "CONCURRENT_SIGNED_STATIC_ACTIONS" if envelopes is None else "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT"
        values = actions if envelopes is None else actions + envelopes
        for cut, value in zip(self.cuts, values, strict=True):
            faces = ("BOTTOM", "TOP") if cut["kind"] == "PIER" else ("LEFT", "RIGHT")
            for k, face in enumerate(faces):
                yield dict(combination=combination, **{k: v for k, v in cut.items() if k not in ("axis", "plane_m", "ends_m")}, cut=face, scope=scope,
                           **dict(zip(WALL_COMPONENTS, value[6 * k:6 * k + 6], strict=True)))
