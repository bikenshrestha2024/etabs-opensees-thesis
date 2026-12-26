"""Audit the two CHS406 common beam envelopes without changing any design.

[REF docs/source/components/nbc105/net20_beam_options.py.md]
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

SOURCE = "20261226_215531"
OPTIONS = ((480, 1000), (500, 1000), (525, 1000), (550, 1000),
           (480, 1050), (480, 1100), (500, 1050))


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _old_depth(row, both):
    # Saved positions use 25 mm cover + 16 mm hoop allowance, irrespective of link chosen.
    def face(text):
        n, db, layers = map(float, text.split())
        d = 1000 - 41 - db / 2 - (layers - 1) * (db + max(db, 25)) / 2
        return n * db**2, d
    faces = [face(row[k]) for k in ("top", "bottom")]
    return min(d for _, d in faces) if both else min(faces, key=lambda f: f[0])[1]


def _use(v, torque, width, d):
    # IS 456:2000 §§40.2.3, 41.3.1 and Table 20. M45, kN, kN·m, mm.
    if not all(math.isfinite(x) and x >= 0 for x in (v, torque, width, d)) or min(width, d) <= 0:
        raise ValueError("Invalid force or section")
    return (v + 1600 * torque / width) * 1000 / (4 * width * d)


def _reaction(pull, left, right, gravity):
    # Larger reaction to a point force between the faces. Moving the cut
    # within either shear span does not remove the point-load contribution.
    if min(left, right) <= 0 or min(pull, gravity) < 0:
        raise ValueError("Invalid apex or gravity")
    return pull * max(left, right) / (left + right) + gravity


def _summary(entries):
    critical = max(entries, key=lambda x: x[0])
    flags = [(beam, zone) for use, beam, zone in entries if use > 1]
    return dict(peak=critical[0], beam=critical[1], zone=critical[2], flags=len(flags),
                beams=len({b for b, _ in flags}), middle=sum(z == "MIDDLE" for _, z in flags))


def _screen(rows, *, old=False, both=True, width=480, depth=1000, reactions=None):
    entries = []
    for r in rows:
        beam, zone = r["beam"], r["zone"]
        if tuple(float(r[k]) for k in ("width_mm", "depth_mm", "fck_MPa")) != (480, 1000, 45):
            raise ValueError("Unexpected source section")
        d0 = _old_depth(r, both) if old else min(float(r[k]) for k in ("top_d_mm", "bottom_d_mm"))
        d = d0 + depth - 1000
        pull = float(r["V_brace_pull_kN" if old else "V_pull_floor_kN"] or 0)
        if reactions is not None and pull:
            pull = reactions[beam]
        # NBC 105:2025 Annex A §4.1.3(e). Keep saved capacity shear at both ends.
        base = max(float(r["V_analysis_kN"]), float(r["V_capacity_kN"]))
        ratio = _use(max(base, pull), abs(float(r["T_kNm"])), width, d)
        if (width, depth) == (480, 1000) and reactions is None and (not old or not both):
            source = float(r["hoops_stress_MPa" if old else "stress_MPa"])
            if not math.isclose(ratio * 4, source, rel_tol=1e-8):
                raise ValueError(f"Cannot reproduce {beam} {zone} shear stress")
        entries.append((ratio, beam, zone))
    return _summary(entries)


def audit(outputs):
    """Return read-only stress sensitivities. [REF docs/source/components/nbc105/net20_beam_options.py.md]"""
    root = Path(outputs)
    folder = root / "NET20_406/BeamBars"
    saved = [root / f"Common480_CHS406x20_P28/M{i}/09_SOFTWARE_DIAGNOSTICS"
             / "REINFORCEMENT_DESIGN" / SOURCE / "Beam_Design.csv" for i in range(7)]
    old = _rows(saved[0])
    if any(_rows(p) != old for p in saved[1:]):
        raise ValueError("M0-M6 schedules differ. Rebuild the common envelope.")
    net = _rows(folder / "Schedule.csv")
    identities = {(r["beam"], r["zone"]) for r in old}
    if len(identities) != 1786 or any(
        len(rows) != len(identities) or {(r["beam"], r["zone"]) for r in rows} != identities
        for rows in (old, net)
    ):
        raise ValueError("Missing, duplicate or mismatched beam zones")
    spans = {r["beam"]: r for r in _rows(folder / "Members.csv")}
    ends = {(r["beam"], r["zone"]): r for r in _rows(folder / "Ends.csv")}
    reactions, residuals = {}, []
    vertical_yield = math.pi * (406.4 - 20) * 20 * 345 / 1000 * 3.8 / math.hypot(3, 3.8)
    for r in old:
        if not r["brace_pull_kN"]:
            continue
        b = r["beam"]
        member = spans[b]
        # M0–M6 common envelope. The inverted-V node is at the centre of a 6 m bay.
        arms, saved_arms = [], []
        for end in ("START", "END"):
            seat = ends[b, end]
            bearing = 600 if seat["support"] == "WALL" else float(seat["width_mm"])
            arms.append(3 - bearing / 2000)
            saved_arms.append(3 if seat["support"] == "WALL" else arms[-1])
        if float(r["span_m"]) != 6 or not math.isclose(1000 * sum(arms), float(member["clear_span_mm"])):
            raise ValueError(f"Check faces and apex for {b}")
        pull = float(r["brace_pull_kN"])
        reactions[b] = _reaction(pull, *arms, float(member["simple_gravity_kN"]))
        # Reproduce both the saved reaction and its separate comparison using 30% residual.
        # The inferred residual is a source diagnostic, never a recommendation.
        span = sum(saved_arms)
        gravity_m = float(r["brace_pull_gravity_kNm"])
        saved_v = _reaction(pull, *saved_arms, gravity_m * 4 * 6 / span**2)
        lever = math.prod(saved_arms) / span
        comparison = (0.70 * vertical_yield * lever + gravity_m) / (pull * lever + gravity_m)
        if (not math.isclose(saved_v, float(r["V_brace_pull_kN"]))
                or not math.isclose(comparison * float(r["brace_pull_use"]), float(r["brace_pull_code_use"]))):
            raise ValueError(f"Cannot reproduce archived brace transfer for {b}")
        residuals.append(1 - pull / vertical_yield)
    return {
        "scope": "Equivalent shear stress only. Fixed actions, no reduction at d. No resize or approval.",
        "saved": _screen(old, old=True, both=False),
        "saved_apexes": len(reactions),
        "inferred_residual_range": [min(residuals), max(residuals)],
        "saved_both_faces": _screen(old, old=True),
        "net_consistent_faces_sensitivity": _screen(net, reactions=reactions),
        "net_full_saved_pull": {f"{w}x{h}": _screen(net, width=w, depth=h) for w, h in OPTIONS},
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    print(json.dumps(audit(parser.parse_args().outputs), indent=2))
