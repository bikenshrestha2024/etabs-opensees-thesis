"""Same-state replay checks on the shared-node lintels. [REF coupling_scan.py.md]"""

import math
from dataclasses import dataclass

from components.model.lintel_beam_hinge import ELEMENT_TAG_BASE, RIGID_LINK_TAG_BASE

from .layout_native_record import FORCE_TOL_KN, OPENINGS, REL_TOL, SLIP_TOL_M

# The zeroLength builder puts the nonlinear shear channel first.
SPRING_DOFS = (3, 1, 2, 4, 5, 6)
DOFS = ("Fx", "Fy", "Fz", "Mx", "My", "Mz")


@dataclass(frozen=True)
class Member:
    opening: str
    role: str
    tag: int
    ends: tuple[int, int]
    span: tuple[float, ...]


def _values(values, n, label):
    if values is None or len(values) != n or not all(map(math.isfinite, values)):
        raise ValueError(f"Invalid coupling response {label}")
    return tuple(values)


def inventory(op, hinges=None):
    """Locate each three-station shared lintel and verify the six offset connections.

    [REF components/model/lintel_beam_hinge.py build_lintel_beam_hinges]
    """
    count = len(OPENINGS) if hinges is None else len(hinges)
    expected = {ELEMENT_TAG_BASE + 3 * k for k in range(1, count + 1)}
    if hinges is None:
        hinges = {str(tag): tag for tag in sorted(expected)}
    if count not in (2, len(OPENINGS)) or set(hinges.values()) != expected:
        raise ValueError("Missing or repeated coupling spring")
    members = []
    for opening, spring in hinges.items():
        first = RIGID_LINK_TAG_BASE + 2 * (spring - ELEMENT_TAG_BASE) - 5
        tags = [spring - 2, spring - 1, spring, *range(first, first + 6)]
        kinds = ["ElasticTimoshenkoBeam3d"] * 2 + ["ZeroLength"] + ["ElasticBeam3d"] * 6
        if any(op.eleType(t) != k for t, k in zip(tags, kinds, strict=True)):
            raise ValueError(f"Unexpected coupling element at {opening}")
        ends = [tuple(op.eleNodes(t)) for t in tags]
        (left, i), (j, right), hinge, *arms = ends
        if (
            hinge != (i, j)
            or len({n for pair in ends for n in pair}) != 10
            or tuple(
                (arm[1] if lower else arm[0])
                for lower, arm in zip(
                    (True, False, True, False, False, True), arms, strict=True
                )
            )
            != (left, left, right, right, i, j)
        ):
            raise ValueError(f"Broken coupling connection at {opening}")
        xyz = {n: _values(op.nodeCoord(n), 3, n) for e in ends for n in e}
        for k, (tag, pair) in enumerate(zip(tags, ends, strict=True)):
            a, b = pair
            span = tuple(y - x for x, y in zip(xyz[a], xyz[b], strict=True))
            dx, dy, dz = span
            if k < 2:
                valid = dx > 0 and dy == dz == 0
                role = "half"
            elif k == 2:
                valid = xyz[a] == xyz[b]
                role = "spring"
            else:
                valid = dz > 0 and dx == dy == 0
                role = "arm"
            if not valid:
                raise ValueError(f"Unexpected opening geometry at {tag}")
            members.append(Member(str(opening), role, tag, pair, span))
    return tuple(members)


def membership(groups):
    """Map every spring, jamb and offset endpoint to its opening IDs."""
    nodes = {}
    for m in groups:
        for node in m.ends:
            nodes.setdefault(node, set()).add(m.opening)
    return {k: sorted(v) for k, v in nodes.items()}


def capture(op, groups):
    """Snapshot the six DOFs at each node, six material pairs and both end wrenches."""
    if not groups or not math.isfinite(op.getTime()):
        raise ValueError("Empty coupling snapshot or invalid time")
    disp = {n: _values(op.nodeDisp(n), 6, n) for n in membership(groups)}
    material = {
        m.tag: tuple(
            _values(op.eleResponse(m.tag, "material", k, "stressStrain"), 2, m.tag)
            for k in range(1, 7)
        )
        for m in groups
        if m.role == "spring"
    }
    force = {m.tag: _values(op.eleForce(m.tag), 12, m.tag) for m in groups}
    return {
        "time_s": op.getTime(),
        "disp": disp,
        "force": force,
        "material": material,
        "groups": groups,
    }


def _residuals(m, data):
    """Global static element action pairs, with r x Fj for an undeformed linear offset."""
    x, y, z = m.span
    f = data["force"][m.tag]
    a, b, c = f[6:9]
    arm = (0, 0, 0, y * c - z * b, z * a - x * c, x * b - y * a)
    for k in range(6):
        yield "end", k, f[k], -f[6 + k] - arm[k], FORCE_TOL_KN
    if m.role == "spring":
        u, v = (data["disp"][n] for n in m.ends)
        for dof, (stress, strain) in zip(
            SPRING_DOFS, data["material"][m.tag], strict=True
        ):
            k = dof - 1
            yield "action", k, stress, f[k + 6], FORCE_TOL_KN
            yield "kinematic", k, strain, v[k] - u[k], SLIP_TOL_M


def compare(before, after):
    """Report signed changes. Each pair must belong to the same displacement state."""
    groups = before["groups"]
    if groups != after["groups"] or before["time_s"] != after["time_s"]:
        raise ValueError("Different coupling model or clock")
    motion = max(
        abs(y - x)
        for n, u in before["disp"].items()
        for x, y in zip(u, after["disp"][n], strict=True)
    )
    events = []
    maxima = [0.0, 0.0]
    slip = rotation = 0.0
    for m in groups:
        i, j = m.ends

        def event(kind, node, k, a, b, m=m, **extra):
            events.append(
                {
                    "opening": m.opening,
                    "tag": m.tag,
                    "role": m.role,
                    "node": node,
                    "dof": k + 1,
                    "channel": kind,
                    "before": a,
                    "after": b,
                    "change": b - a,
                    **extra,
                }
            )

        f, g = (d["force"][m.tag] for d in (before, after))
        for k, (x, y) in enumerate(zip(f, g, strict=True)):
            dof = k % 6
            maxima[dof // 3] = max(maxima[dof // 3], abs(y - x))
            if x != y:
                event(DOFS[dof], m.ends[k // 6], dof, x, y)
        if m.role == "spring":
            p, q = (d["material"][m.tag] for d in (before, after))
            for dof, (x, u), (y, v) in zip(SPRING_DOFS, p, q, strict=True):
                k = dof - 1
                maxima[k // 3] = max(maxima[k // 3], abs(y - x))
                if k < 3:
                    slip = max(slip, abs(v - u))
                else:
                    rotation = max(rotation, abs(v - u))
                if x != y or u != v:
                    event(
                        "material",
                        j,
                        k,
                        x,
                        y,
                        from_node=i,
                        deformation_before=u,
                        deformation_after=v,
                    )
        for state, d in (("before", before), ("after", after)):
            for kind, k, x, y, tol in _residuals(m, d):
                if not math.isclose(x, y, rel_tol=REL_TOL, abs_tol=tol):
                    events.append(
                        {
                            "opening": m.opening,
                            "tag": m.tag,
                            "role": m.role,
                            "ends": m.ends,
                            "dof": k + 1,
                            "channel": kind,
                            "state": state,
                            "observed": x,
                            "expected": y,
                            "error": x - y,
                        }
                    )
    return {
        "nodes": len(before["disp"]),
        "openings": len(before["material"]),
        "elements": len(groups),
        "changed": sum("change" in e for e in events),
        "max_force_change_kN": maxima[0],
        "max_moment_change_kNm": maxima[1],
        "max_slip_change_m": slip,
        "max_rotation_change_rad": rotation,
        "max_displacement_change": motion,
        "events": events,
        "balanced": not events and motion == 0,
    }
