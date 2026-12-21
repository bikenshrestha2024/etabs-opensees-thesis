"""Node-to-node and element-to-element force transfer check of an OpenSees domain.

Generalises the per-node end-action balance of tools/kobe_recovery/m6_joint_equilibrium
(Cut.sample) to any assembled model: the main building and the M6 study cuts.

Basis (OpenSees source, commit 7c26b36, read 2026-12-21):
- Domain::calculateNodalReactions (Domain.cpp:3886) re-applies the loads, sets every
  node reaction to -unbalanced load (Node::resetReactionForce, Node.cpp:2177) and adds
  each element's resisting force. Node::getUnbalancedLoad (Node.cpp:1045) is the applied
  nodal load that nodeUnbalance returns. So, per node,
      residual = sum(element end forces) - applied = nodeReaction.
- eleForce returns the element's "forces" response (OpenSeesOutputCommands.cpp:1128).
  The residual is cross-checked against nodeReaction to catch an element whose "forces"
  response is not its global resisting force.

Diagnostic only, not engineering acceptance. Static state only: no inertia or damping.
Units follow the model (kN, m).

[REF docs/source/components/validation/nodal_transfer.py.md]
"""
from __future__ import annotations

import math
from collections import defaultdict

DOF_NAMES = ("UX", "UY", "UZ", "RX", "RY", "RZ")
FORCE_TOL = 1e-4   # kN, pre-existing numerical limit of m6_joint_equilibrium.balanced
MOMENT_TOL = 1e-3  # kN m, same source
RELATIVE_TOL = 1e-6
COINCIDENT = 1e-9  # m
DIAPHRAGM_DOFS = {(1, 2, 6): 2, (1, 3, 5): 1, (2, 3, 4): 0}  # constrained DOFs -> axis normal to the plane


def _vec(values, n=6):
    out = [float(v) for v in values]
    return out + [0.0] * (n - len(out))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _tol(dof):
    return FORCE_TOL if dof < 3 else MOMENT_TOL


def normalise(snapshot):
    """Return a snapshot with int tags and float lists (JSON round trip safe). [REF docs/source/components/validation/nodal_transfer.py.md]"""
    s = snapshot
    elements = {int(t): dict(type=str(e["type"]), nodes=[int(n) for n in e["nodes"]],
                             force=[float(v) for v in e["force"]])
                for t, e in s["elements"].items()}
    return dict(
        nodes={int(n): [float(v) for v in p] for n, p in s["nodes"].items()},
        ndf={int(n): int(v) for n, v in s["ndf"].items()},
        fixed={int(n): sorted(int(d) for d in v) for n, v in s.get("fixed", {}).items()},
        mp=[dict(retained=int(m["retained"]), constrained=int(m["constrained"]),
                 dofs=sorted(int(d) for d in m["dofs"])) for m in s.get("mp", [])],
        elements=elements,
        applied={int(n): [float(v) for v in f] for n, f in s.get("applied", {}).items()},
        reaction={int(n): [float(v) for v in f] for n, f in s.get("reaction", {}).items()},
        families={int(t): str(f) for t, f in s.get("families", {}).items()},
        label=str(s.get("label", "")), state=str(s.get("state", "")))


def orientation(snapshot, tag):
    """Geometric class of an element from its node coordinates. [REF docs/source/components/validation/nodal_transfer.py.md]"""
    e = snapshot["elements"][tag]
    xyz = [snapshot["nodes"][n] for n in e["nodes"]]
    if len(xyz) == 2:
        d = [b - a for a, b in zip(*xyz)]
        length = math.sqrt(sum(v * v for v in d))
        if length < COINCIDENT:
            return "zero_length"
        c = abs(d[2]) / length
        return "vertical" if c > 0.9 else "horizontal" if c < 0.1 else "inclined"
    if len(xyz) >= 3:
        a, b, c = xyz[0], xyz[1], xyz[2]
        d = xyz[3] if len(xyz) >= 4 else xyz[2]
        n = _cross([c[i] - a[i] for i in range(3)], [d[i] - b[i] for i in range(3)]) if len(xyz) >= 4 \
            else _cross([b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)])
        size = math.sqrt(sum(v * v for v in n))
        if size < COINCIDENT:
            return "degenerate"
        cz = abs(n[2]) / size
        return "horizontal_plate" if cz > 0.9 else "vertical_plate" if cz < 0.1 else "inclined_plate"
    return "single_node"


def family(snapshot, tag):
    """User group if given, else element type plus geometric class. [REF docs/source/components/validation/nodal_transfer.py.md]"""
    given = snapshot.get("families", {}).get(tag)
    return given or f"{snapshot['elements'][tag]['type']}:{orientation(snapshot, tag)}"


def end_forces(snapshot):
    """Split each element force vector into per-node 6-vectors.

    Returns ({node: [(element, 6-vector)]}, unresolved list). An element is unresolved when
    its force vector length differs from the sum of its nodes' DOF counts.
    [REF docs/source/components/validation/nodal_transfer.py.md]"""
    by_node, unresolved = defaultdict(list), []
    for tag, e in sorted(snapshot["elements"].items()):
        sizes = [snapshot["ndf"][n] for n in e["nodes"]]
        problem = ("force length differs from node DOFs" if len(e["force"]) != sum(sizes) else
                   "nonfinite force" if not all(math.isfinite(v) for v in e["force"]) else None)
        if problem:
            unresolved.append(dict(element=tag, type=e["type"], nodes=len(e["nodes"]),
                                   force_components=len(e["force"]), expected=sum(sizes), problem=problem))
            continue
        start = 0
        for n, size in zip(e["nodes"], sizes):
            by_node[n].append((tag, _vec(e["force"][start:start + size])))
            start += size
    return by_node, unresolved


def _constraint_kind(snapshot, retained, constrained, dofs):
    d = [b - a for a, b in zip(snapshot["nodes"][retained], snapshot["nodes"][constrained])]
    if max(abs(v) for v in d) < COINCIDENT:
        return "coincident", d
    if all(k <= 3 for k in dofs):
        return "translations_only", d
    axis = DIAPHRAGM_DOFS.get(tuple(dofs))
    if axis is not None and abs(d[axis]) < COINCIDENT:
        return "rigid_diaphragm", d
    if dofs == [1, 2, 3, 4, 5, 6]:
        return "rigid_link_beam_assumed", d
    return "unresolved", d


def transfer_to_retained(residual, kind, offset, dofs):
    """Virtual-work image at the retained node of a constrained node's residual.

    Rigid kinematics u_c = u_r + theta_r x d give F_r = F_c and M_r = M_c + d x F_c, using only
    the constrained DOFs. Returns None when the constraint kind is unresolved.
    [REF docs/source/components/validation/nodal_transfer.py.md]"""
    if kind == "unresolved":
        return None
    f = [residual[i] if (i + 1) in dofs else 0.0 for i in range(6)]
    out = list(f)
    if kind in ("rigid_diaphragm", "rigid_link_beam_assumed"):
        m = _cross(offset, f[:3])
        for i in range(3):
            out[3 + i] += m[i]
        if kind == "rigid_diaphragm":
            out = [v if (i + 1) in dofs else 0.0 for i, v in enumerate(out)]
    return out


def analyse(snapshot, *, relative_tol=RELATIVE_TOL, top=25):
    """Node balance, constraint transfer, support shares and element-family transfer. [REF docs/source/components/validation/nodal_transfer.py.md]"""
    s = normalise(snapshot)
    nonfinite_nodes = sorted(n for n in s["nodes"] if not all(
        math.isfinite(v) for v in (*s["applied"].get(n, ()), *s["reaction"].get(n, ()))))
    for n in nonfinite_nodes:  # reported, then excluded so every table stays finite
        s["applied"].pop(n, None)
        s["reaction"].pop(n, None)
    by_node, unresolved = end_forces(s)
    bad_nodes = {n for u in unresolved for n in s["elements"][u["element"]]["nodes"]}
    constrained, receives = defaultdict(set), defaultdict(set)
    for m in s["mp"]:
        constrained[m["constrained"]].update(m["dofs"])
        receives[m["retained"]].update(m["dofs"])  # checked by the transfer closure in (3)
    residual, gross = {}, {}
    for n in s["nodes"]:
        ends = [f for _, f in by_node.get(n, [])]
        applied = _vec(s["applied"].get(n, ()))
        residual[n] = [sum(f[i] for f in ends) - applied[i] for i in range(6)]
        gross[n] = [sum(abs(f[i]) for f in ends) + abs(applied[i]) for i in range(6)]

    def flag(value, scale, dof):
        return abs(value) > _tol(dof) and abs(value) > relative_tol * max(scale, 1.0)

    # (1) Snapshot consistency against the solver's own reactions
    consistency = []
    for n, r in residual.items():
        if n in s["reaction"] and n not in bad_nodes:
            react = _vec(s["reaction"][n])
            for i in range(s["ndf"][n]):
                diff = r[i] - react[i]
                if flag(diff, gross[n][i], i):
                    consistency.append(dict(node=n, dof=DOF_NAMES[i], residual=r[i], reaction=react[i],
                                            difference=diff))

    # (2) Free DOFs: should be in balance
    free = []
    for n, r in residual.items():
        for i in range(s["ndf"][n]):
            if (i + 1) in s["fixed"].get(n, ()) or (i + 1) in constrained.get(n, ()) \
                    or (i + 1) in receives.get(n, ()):
                continue
            if flag(r[i], gross[n][i], i):
                free.append(dict(node=n, dof=DOF_NAMES[i], residual=r[i], gross=gross[n][i],
                                 incomplete=n in bad_nodes))
    free.sort(key=lambda d: -abs(d["residual"]))

    # (3) Constraint transfer to retained nodes
    closure = defaultdict(lambda: [0.0] * 6)
    groups = defaultdict(lambda: dict(constrained=0, kinds=set(), unresolved=0))
    for m in s["mp"]:
        r, c = m["retained"], m["constrained"]
        kind, offset = _constraint_kind(s, r, c, m["dofs"])
        g = groups[r]
        g["constrained"] += 1
        g["kinds"].add(kind)
        moved = transfer_to_retained(residual[c], kind, offset, m["dofs"])
        if moved is None:
            g["unresolved"] += 1
            continue
        for i in range(6):
            closure[r][i] += moved[i]
    retained_rows = []
    for r, g in sorted(groups.items()):
        total = [residual[r][i] + closure[r][i] for i in range(6)]
        fixed = s["fixed"].get(r, ())
        free_peak = max(((abs(total[i]), i) for i in range(s["ndf"][r]) if (i + 1) not in fixed),
                        default=(0.0, 0))
        retained_rows.append(dict(
            retained=r, constrained_nodes=g["constrained"], kinds=";".join(sorted(g["kinds"])),
            unresolved_links=g["unresolved"], max_free_residual=free_peak[0],
            max_free_dof=DOF_NAMES[free_peak[1]],
            closes=g["unresolved"] == 0 and free_peak[0] <= _tol(free_peak[1]),
            **{f"sum_{DOF_NAMES[i]}": total[i] for i in range(6)}))

    # (4) Element-family transfer at shared nodes and support shares
    names = {t: family(s, t) for t in s["elements"]}
    interfaces, pair_summary, support_share = [], {}, defaultdict(lambda: [0.0] * 6)
    for n, ends in by_node.items():
        per = defaultdict(lambda: [0.0] * 6)
        for tag, f in ends:
            for i in range(6):
                per[names[tag]][i] += f[i]
        for fam, f in per.items():
            for d in s["fixed"].get(n, ()):
                support_share[fam][d - 1] += f[d - 1]
        if len(per) < 2:
            continue
        key = " | ".join(sorted(per))
        summary = pair_summary.setdefault(key, dict(families=key, nodes=0, max_force=0.0, max_moment=0.0,
                                                    max_node=None))
        summary["nodes"] += 1
        for fam, f in sorted(per.items()):
            force, moment = math.hypot(*f[:3]), math.hypot(*f[3:])
            interfaces.append(dict(node=n, families=key, family=fam, force_resultant=force,
                                   moment_resultant=moment, **{DOF_NAMES[i]: f[i] for i in range(6)}))
            if force > summary["max_force"]:
                summary["max_force"], summary["max_node"] = force, n
            summary["max_moment"] = max(summary["max_moment"], moment)
    interfaces.sort(key=lambda d: (-d["force_resultant"], d["node"], d["family"]))
    support_rows = [dict(family=f, **{DOF_NAMES[i]: v[i] for i in range(6)})
                    for f, v in sorted(support_share.items())]
    reaction_total = [0.0] * 6  # fixed DOFs only: a diaphragm master is fixed in UZ, RX, RY alone
    applied_at_supports = [0.0] * 6  # sum(support_share) - this = reaction_total
    for n, dofs in s["fixed"].items():
        react, load = _vec(s["reaction"].get(n, ())), _vec(s["applied"].get(n, ()))
        for d in dofs:
            reaction_total[d - 1] += react[d - 1]
            applied_at_supports[d - 1] += load[d - 1]

    loaded = any(abs(v) > 0.0 for f in s["applied"].values() for v in f) or any(
        abs(v) > 0.0 for e in s["elements"].values() for v in e["force"])
    nonfinite = nonfinite_nodes or any(u["problem"] == "nonfinite force" for u in unresolved)
    status = ("NONFINITE_VALUES" if nonfinite else
              "NO_LOAD_STATE" if not loaded else
              "INCOMPLETE_ELEMENT_FORCES" if unresolved else
              "SNAPSHOT_INCONSISTENT" if consistency else
              "FREE_DOF_IMBALANCE" if free else
              "CONSTRAINT_TRANSFER_OPEN" if any(not r["closes"] for r in retained_rows) else
              "BALANCED_WITHIN_SCREENING_TOLERANCE")
    return dict(
        status=status, label=s.get("label", ""), state=s.get("state", ""),
        counts=dict(nodes=len(s["nodes"]), elements=len(s["elements"]), fixed_nodes=len(s["fixed"]),
                    constraints=len(s["mp"]), retained_nodes=len(groups), unresolved_elements=len(unresolved),
                    nonfinite_nodes=len(nonfinite_nodes),
                    free_dof_flags=len(free), consistency_flags=len(consistency),
                    shared_family_nodes=len({d["node"] for d in interfaces})),
        tolerances=dict(force_kN=FORCE_TOL, moment_kNm=MOMENT_TOL, relative=relative_tol),
        unresolved_elements=unresolved, nonfinite_nodes=nonfinite_nodes, consistency=consistency[:top], free_dof_imbalance=free[:top],
        retained=retained_rows, family_pairs=sorted(pair_summary.values(), key=lambda d: d["families"]),
        interfaces=interfaces, support_share=support_rows,
        support_reaction_total={DOF_NAMES[i]: reaction_total[i] for i in range(6)},
        applied_at_supports={DOF_NAMES[i]: applied_at_supports[i] for i in range(6)},
        note="Screening tolerances, not acceptance limits. Constrained DOFs carry constraint "
             "actions that are checked after transfer to the retained node.")


def snapshot_from_domain(ops, *, label="", state="", families=None):
    """Read nodes, fixity, MP constraints, element forces, applied loads and reactions. [REF docs/source/components/validation/nodal_transfer.py.md]"""
    ops.reactions()
    nodes = {int(n): list(ops.nodeCoord(n)) for n in ops.getNodeTags()}
    fixed = {int(n): [int(d) for d in ops.getFixedDOFs(n)] for n in ops.getFixedNodes()}
    mp = []
    for r in sorted(set(int(v) for v in ops.getRetainedNodes())):
        for c in sorted(set(int(v) for v in ops.getConstrainedNodes(r))):
            mp.append(dict(retained=r, constrained=c, dofs=[int(d) for d in ops.getConstrainedDOFs(c, r)]))
    elements = {}
    for t in ops.getEleTags():
        elements[int(t)] = dict(type=str(ops.eleType(t)), nodes=[int(n) for n in ops.eleNodes(t)],
                                force=[float(v) for v in (ops.eleForce(t) or [])])
    def ndf(n):
        value = ops.getNDF(n)
        return int(value[0] if isinstance(value, (list, tuple)) else value)

    return dict(label=label, state=state, nodes=nodes, ndf={n: ndf(n) for n in nodes},
                fixed=fixed, mp=mp, elements=elements,
                applied={n: list(ops.nodeUnbalance(n)) for n in nodes},
                reaction={n: list(ops.nodeReaction(n)) for n in nodes},
                families={int(k): str(v) for k, v in (families or {}).items()})
