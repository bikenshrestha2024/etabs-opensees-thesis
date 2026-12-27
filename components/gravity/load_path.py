"""Follow every gravity load of a case from the floor through beams, columns and walls to the 32 supports.

Each source pattern is applied alone at its full, unfactored value. The check asks three things: does the whole load arrive at the supports,
who brings it to the columns and walls, and does the beam moment stay the same on both sides of a mesh node. The last one failed with the
floor element used until 26 December 2026, when the slab carried load that belongs to the beams.
[REF docs/source/components/gravity/load_path.py.md]
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import openseespy.opensees as ops

from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

SUPPORTS = 32
LARGEST_GAP = .5                        # percent of a floor load that no beam, brace or slab accounts for
LARGEST_JUMP = .05                      # mean moment jump at the beam nodes inside a span, over the mean beam moment
FIELDS = ("pattern", "floor_kN_m2", "applied_kN", "supports_kN", "base_columns_percent", "beams_bring_percent", "braces_bring_percent", "slab_brings_percent", "moment_jump", "status")


def _floor_intensity(payload, pattern, total):
    """Mean kN/m² over the assigned floor objects. [REF docs/source/components/gravity/load_path.py.md]"""
    rows = [r for r in payload["load_provenance"] if r["pattern"] == pattern]
    if not rows or any(r["component"] != "area_load" for r in rows):
        return None
    floors = [s for s in payload["shells"] if s["category"] == "FLOOR"]
    if all("source" not in r for r in rows) and all("object" not in s for s in floors):
        # Legacy single-bay fixtures have no source IDs.
        area = sum(s["area"] for s in floors)
    else:
        names = {str(r.get("source", "")) for r in rows}
        if any(not key.startswith("AREA:") or not key[5:] for key in names):
            return None
        assigned = {key[5:] for key in names}
        if not assigned.issubset({str(s["object"]) for s in floors if "object" in s}):
            return None
        area = sum(s["area"] for s in floors if "object" in s and str(s["object"]) in assigned)
    return total / area if area > 0 else None


def trace(payload, left_out=()):
    """One row per gravity pattern for the elastic model that is loaded in OpenSees.

    ``left_out`` names the braces that hold a damper. They are not built and carry no gravity load.
    [REF docs/source/components/gravity/load_path.py.md]
    """
    height = {int(n): float(xyz[2]) for n, xyz in payload["nodes"].items()}
    frames = [(FRAME_SOLVER_TAG_BASE + i, f) for i, f in enumerate(payload["frames"])]
    beams = [(t, f) for t, f in frames if f["category"] == "BEAM"]
    lowest = min(height.values())
    built = set(ops.getEleTags())
    missing = {str(f["object"]) for t, f in frames if f["category"] == "BRACE" and t not in built} ^ set(map(str, left_out))
    if missing:
        raise ValueError("Braces that are not in the model as planned: " + ", ".join(sorted(missing)))
    braces = [(t, f) for t, f in frames if f["category"] == "BRACE" and t in built]
    first_shell = FRAME_SOLVER_TAG_BASE + len(frames)
    base = [(t, f) for t, f in frames if f["category"] == "COLUMN" and min(height[int(n)] for n in f["nodes"]) - lowest < .01]
    upright = {int(n) for _, f in frames if f["category"] == "COLUMN" for n in f["nodes"]}
    upright |= {int(n) for s in payload["shells"] if s["category"] == "SHEAR WALL" for n in s["nodes"]}
    slab = [(first_shell + i, [k for k, n in enumerate(s["nodes"]) if int(n) in upright]) for i, s in enumerate(payload["shells"]) if s["category"] == "FLOOR"]
    slab = [(t, corners) for t, corners in slab if corners]
    ground = [n for n in ops.getFixedNodes() if height.get(n, 1.) - lowest < .01 and 3 in ops.getFixedDOFs(n)]
    rows = []
    for tag, (pattern, loads) in enumerate(payload["unfactored_patterns"].items(), 990001):
        total = -sum(v[2] for v in loads.values())
        if total <= 0:
            continue
        ops.wipeAnalysis()
        ops.timeSeries("Constant", tag)
        ops.pattern("Plain", tag, tag)
        for n, v in loads.items():
            ops.load(int(n), *v)
        for name, *values in (("constraints", "Transformation"), ("numberer", "RCM"), ("system", "UmfPack"), ("test", "NormDispIncr", 1e-8, 20),
                              ("algorithm", "Newton"), ("integrator", "LoadControl", 0.), ("analysis", "Static")):
            getattr(ops, name)(*values)
        if ops.analyze(1):
            raise RuntimeError(f"The gravity step of {pattern} did not finish.")
        ops.reactions()
        reaction = sum(ops.nodeReaction(n, 3) for n in ground)
        columns = sum(abs(ops.eleResponse(t, "localForce")[0]) for t, _ in base)
        brought, ends, moments, last = 0., [], [], None
        for t, f in beams:
            world, own = ops.eleResponse(t, "globalForce"), ops.eleResponse(t, "localForce")
            first, second = map(int, f["nodes"])
            brought += sum(world[k] for n, k in ((first, 2), (second, 8)) if n in upright)
            moments.append(max(abs(own[4]), abs(own[10])))
            if last and last[0] == f["object"] and last[1] == first and first not in upright:
                ends.append(abs(last[2] + own[4]))
            last = f["object"], second, own[10]
        held = sum(ops.eleResponse(t, "globalForce")[6 * k + 2] for t, f in braces for k, n in enumerate(f["nodes"]) if int(n) in upright)
        direct = sum(force[6 * k + 2] for t, corners in slab for force in [ops.eleResponse(t, "forces")] for k in corners)
        ops.remove("loadPattern", tag)
        on_floor = -sum(v[2] for n, v in loads.items() if int(n) not in upright)
        shares = [100 * part / on_floor for part in (brought, held, direct)]
        jump = (sum(ends) / len(ends)) / (sum(moments) / len(moments)) if ends else 0.
        good = len(ground) == SUPPORTS and abs(reaction / total - 1) < 1e-6 and abs(sum(shares) - 100) < LARGEST_GAP and jump < LARGEST_JUMP
        rows.append(dict(pattern=pattern, floor_kN_m2=_floor_intensity(payload, pattern, total), applied_kN=total, supports_kN=reaction,
                         base_columns_percent=100 * columns / total, beams_bring_percent=shares[0], braces_bring_percent=shares[1],
                         slab_brings_percent=shares[2], moment_jump=jump, status="PASS" if good else "FAIL"))
    return rows


def main(argv=None):
    """Build one case, check its load path and save the table beside its other checks. [REF docs/source/components/gravity/load_path.py.md]"""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("case", type=Path)
    case = parser.parse_args(argv).case
    from components.model import assembly

    payload = json.loads((case / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    report = assembly.build_complete_model(str(case), mode="elastic", preload=False, limit_state="ULS")
    try:
        rows = trace(payload, report["damper_hosts"]["frames"])
    finally:
        ops.wipe()
    out = case / "09_SOFTWARE_DIAGNOSTICS" / "LOAD_PATH"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "Gravity_Load_Path.csv", "w", newline="", encoding="utf-8-sig") as handle:
        table = csv.DictWriter(handle, FIELDS)
        table.writeheader()
        table.writerows(rows)
    for r in rows:
        floor = f" ({r['floor_kN_m2']:.2f} kN/m2)" if r["floor_kN_m2"] else ""
        print(f"[RESULT] {r['pattern']}{floor}: {r['applied_kN']:,.0f} kN applied, {r['supports_kN']:,.0f} kN at {SUPPORTS} supports · "
              f"beams bring {r['beams_bring_percent']:.0f} %, braces {r['braces_bring_percent']:.1f} %, slab {r['slab_brings_percent']:.0f} % · {r['status']}")
    return 0 if all(r["status"] == "PASS" for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
