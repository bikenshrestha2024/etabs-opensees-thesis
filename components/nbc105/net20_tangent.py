"""Independent support-only recovery with preload geometric stiffness.
[REF docs/validation/NET20_TANGENT.md]
"""

import re

import numpy as np

from components.nbc105.p28_linear import require, save


def _increment(axis, length, preload, current, relative):
    # Default PDeltaCrdTransf3d, no offsets. X is the unit member axis.
    # Replace the rotating-force contribution, leaving axial action intact.
    transverse = relative - axis * (relative @ axis)
    return (preload - current) / length * transverse


class _Frames:
    def __init__(self, frames):
        self.frames = frames

    def apply(self, ops, sizes, baseline, forces, reactions, sign):
        start = np.cumsum(sizes) - sizes
        for k, i, j, x, length, preload, ri, rj in self.frames:
            require(sizes[k] == 12, "PDelta frame width")
            p = start[k]
            # Recover raw, unnormalized q0 from the J end. No frame loads.
            q0 = (baseline[p + 6:p + 9] + sign * forces[p + 6:p + 9]) @ x
            relative = np.subtract(ops.nodeDisp(i)[:3], ops.nodeDisp(j)[:3])
            delta = sign * _increment(x, length, preload, q0, relative)
            forces[p:p + 3] += delta
            forces[p + 6:p + 9] -= delta
            if ri is not None:
                reactions[ri, :3] += delta
            if rj is not None:
                reactions[rj, :3] -= delta


def prepare(ops, supports, tags, delta_tags):
    """Capture preload axial forces before RSA. [REF docs/validation/NET20_TANGENT.md]"""
    indices = {node: r for r, node in enumerate(supports)}
    frames = []
    for k, tag in enumerate(tags):
        if tag not in delta_tags:
            continue
        i, j = ops.eleNodes(tag)
        require(i in indices or j in indices, "non-support frame in audit")
        chord = np.subtract(ops.nodeCoord(j), ops.nodeCoord(i))
        length = np.linalg.norm(chord)
        require(length > 0, "zero length")
        x = chord / length
        n = np.array(ops.eleForce(tag)[6:9]) @ x
        frames.append((k, i, j, x, length, n, indices.get(i), indices.get(j)))
    require(bool(frames), "missing PDelta supports")
    return _Frames(frames)


def record(folder, state, rows, part, raw, frames):
    """Retain each signed comparison before combination. [REF docs/validation/NET20_TANGENT.md]"""
    records = []
    for j, (gm, _, _, _, reaction, sa) in enumerate(rows):
        row = dict(mode=j + 1, frames=len(frames.frames))
        for i, axis in enumerate("XYZ"):
            applied = gm * sa * part[j, i]
            original = raw[j, :, i].sum()
            recovered = reaction[:, i].sum()
            row[axis + "_inertia_kN"] = applied
            row[axis + "_raw_kN"] = original
            row[axis + "_tangent_kN"] = recovered
            row[axis + "_raw_error_kN"] = original + applied
            row[axis + "_tangent_error_kN"] = recovered + applied
        records.append(row)
    save(folder / (state + "_modal_balance.csv"), records)


def instrument(text):
    """Apply only to the pinned support replay. [REF docs/validation/NET20_TANGENT.md]"""
    require(all(k not in text for k in ("-jntOffset", "-consistent", "ops.eleLoad")),
            "unsupported frame offsets, applied loads or transformation")
    tags = {int(t) for t in re.findall(
        r"ops\.geomTransf\('Linear' if first else 'PDelta', (\d+),", text)}
    beams = {int(t) for t in re.findall(r"ops\.element\('elasticBeamColumn', (\d+),", text)}
    require(bool(tags) and tags <= beams, "unidentified PDelta frame")
    patches = (
        ("    rsa(1, 0., 1)\n    fixed = set(supports)", "    fixed = set(supports)"),
        ("    baseline = forces()", """    frames = tangent.prepare(ops, supports, tags, delta_tags)
    rsa(1, 0., 1)
    raw_supports = []
    baseline = forces()"""),
        ("        rows.append((gm, torque, level, _masters()*sign, reaction, sa))",
         """        raw_supports.append(reaction.copy())
        frames.apply(ops, sizes, baseline, modal[j], reaction, sign)
        rows.append((gm, torque, level, _masters()*sign, reaction, sa))
    raw_supports = np.asarray(raw_supports)
    tangent.record(folder, state, rows, part, raw_supports, frames)"""),
        ('            results[key]["error"] = error',
         """            results[key]["error"] = error
            results[key]["unadjusted"] = scale*cqc(raw_supports[:,:,i].sum(axis=1)*gamma, rho)"""),
    )
    for old, new in patches:
        require(text.count(old) == 1, "unexpected replay source around " + old[:40])
        text = text.replace(old, new)
    return text, tags
