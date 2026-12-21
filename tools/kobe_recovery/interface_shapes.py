"""Capture displacements of cut boundaries in the M6 elastic reference.

[REF interface_shapes.py.md] Use the same isolated process as layout_basis.
"""

import json
from pathlib import Path
from unittest.mock import patch

from . import layout_basis as basis

ROOT = Path("Joint_Review/Consistency/NodePhases/Interface")
REFERENCE = Path("Layouts_Study/Diagonal/Apex/Bases/M6")


def capture(out=ROOT):
    """Keep the six components while the extractor still has the live eigensystem."""
    basis.configure()
    import edge_modal as m
    import numpy as np

    previous = json.loads((REFERENCE / "Basis.json").read_bytes())
    if previous["extractor"] != basis.digest(Path(basis.__file__)):
        raise ValueError("Changed modal extraction")
    wipe = m.ops.wipe

    def capture_before_wipe():
        if (out / "Basis.json").is_file():
            tags = m.ops.getNodeTags()
            masses = np.array([m.ops.nodeMass(n)[:3] for n in tags])
            phi = np.empty((len(tags), 96, 6))
            for k in range(96):
                p = np.asarray([m.ops.nodeEigenvector(n, k + 1) for n in tags])
                phi[:, k, :] = p / np.sqrt(np.sum(masses * p[:, :3] ** 2))
            if not np.isfinite(phi).all():
                raise ValueError("Invalid interface vectors")
            np.savez(
                out / "Shapes.npz",
                node_id=tags,
                phi=phi,
                xyz=[m.ops.nodeCoord(n) for n in tags],
            )
        wipe()

    if out.exists():
        raise FileExistsError(out)
    with patch.object(m.ops, "wipe", capture_before_wipe):
        basis.run(out, "M6", chevron=True)
    result = validate(out, previous)
    (out / "Verified.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(result)


def sign_match(a, b):
    """Eigenvector signs can change. Do not accept changed shapes or clusters."""
    import numpy as np

    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Inconsistent projection")
    sign = np.where((a * b).sum(axis=0) < 0, -1, 1)
    if not np.allclose(a * sign, b, atol=1e-9, rtol=1e-6):
        raise ValueError("Different mode shapes")
    return sign


def validate(out, previous):
    import numpy as np

    current = json.loads((out / "Basis.json").read_bytes())
    if any(
        current[k] != previous[k] for k in ("model", "source", "mode_count", "layout")
    ):
        raise ValueError("Changed model provenance")
    for folder, meta in ((out, current), (REFERENCE, previous)):
        for name, expected in meta["artifacts"].items():
            if basis.digest(folder / name) != expected:
                raise ValueError("Changed basis")
    with (
        np.load(out / "Shapes.npz") as saved,
        np.load(out / "Modes.npz") as new,
        np.load(REFERENCE / "Modes.npz") as old,
    ):
        sign = sign_match(new["Inverted"], old["Inverted"])
        if not np.allclose(new["periods"], old["periods"], rtol=1e-6, atol=1e-10):
            raise ValueError("Changed periods")
        ids = {n: i for i, n in enumerate(saved["node_id"])}
        xyz, shapes = saved["xyz"], saved["phi"][:, :, :3]
        pairs = json.loads((out / "Midpoints.json").read_bytes())["Inverted"]
        errors = []
        for row, (i, j) in zip(new["Inverted"], pairs, strict=True):
            axis = xyz[ids[j]] - xyz[ids[i]]
            d = (shapes[ids[j]] - shapes[ids[i]]) @ (axis / np.linalg.norm(axis))
            errors.append(float(abs(row - d).max()))
        if len(errors) != 40 or max(errors) > 1e-12:
            raise ValueError("Incorrect work point shapes")
        return {
            "shape_sha256": basis.digest(out / "Shapes.npz"),
            "modal_sha256": previous["artifacts"]["Modes.npz"],
            "to_reference_sign": sign.tolist(),
            "nodes": len(ids),
            "max_projection_error": max(errors),
        }


if __name__ == "__main__":
    capture()
