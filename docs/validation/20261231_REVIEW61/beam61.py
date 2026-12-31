"""[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]
Draw the current beam face bars and a paired-leg geometry hypothesis.

From the project root use python -B beam61.py [--out <new output folder>].
Reads two frozen tables at 9d82ff626 and the archived Review 60 beam-storey map.
No model or design changes.
"""

import argparse
from collections import defaultdict
import csv
import hashlib
from itertools import combinations, groupby
import io
import json
import math
from pathlib import Path
import sys

TABLES = Path("docs/validation/20261230_FINAL_SIZES/Tables")
OUT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61")
HASHES = {
    "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    "Sections.csv": "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    "M0Beam60.csv": "3ad1054f48f39d5661fb9fc96329b7d1d4827660599b8d1a0527311a71b4b115",
}


def read(name):
    """[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]"""
    root = OUT.parent / "REVIEW_60" if name == "M0Beam60.csv" else TABLES
    raw = (root / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f"{name} differs from 9d82ff626")
    return [
        r
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if r.get("kind", "BEAM") == "BEAM"
    ]


def ranges(numbers):
    """[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]"""
    parts = []
    for _, group in groupby(enumerate(sorted(numbers)), lambda item: item[1] - item[0]):
        values = [x[1] for x in group]
        parts.append(
            str(values[0]) if len(values) == 1 else f"{values[0]}–{values[-1]}"
        )
    return ", ".join(parts)


def fmt(values):
    """[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]"""
    return " ".join(f"{v:.3f}".rstrip("0").rstrip(".") for v in values)


def section(r, zones, storeys):
    # Section axes are local y across the beam and positive z upwards.
    """[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]"""
    bars = [
        (y, z, math.sqrt(a / math.pi))
        for y, z, a in json.loads(r["fibres_y_z_mm_area_mm2"])
    ]
    top, bottom = max(b[1] for b in bars), min(b[1] for b in bars)
    faces = [[b for b in bars if b[1] == level] for level in (top, bottom)]
    counts = [len(f) for f in faces]
    legs = int(r["legs_y"])
    if min(counts) >= legs:
        return None
    width, depth, hoop, pitch = [
        float(r[k]) for k in ("width_mm", "depth_mm", "link_mm", "pitch_mm")
    ]
    assert width == 650 and float(r["fy_MPa"]) == 550 and legs in (4, 6)
    assert len(bars) == int(r["bars"])
    edges = [sorted(y + radius for y, _, radius in f if y > 0) for f in faces]
    outer = edges[0][-1]
    assert math.isclose(outer, edges[1][-1])
    dense = max(edges, key=len)
    mismatch = legs == 6 and counts == [6, 4]
    if mismatch:
        inner = dense[:-1]
    elif legs == 6:
        assert counts == [2, 2]
        inner = [outer / 5, 3 * outer / 5]
    elif max(counts) >= 4:
        inner = [min(dense[:-1], key=lambda e: abs(e - outer / 3))]
    else:
        inner = [outer / 3]
    # Positive leg positions are inner tangent edges. Mirror them about y = 0.
    targets = sorted(s * x for s in (-1, 1) for x in inner + [outer])
    face_z = [
        sign * max(sign * z + radius for _, z, radius in face)
        for sign, face in zip((1, -1), faces)
    ]
    missing, proposed = [], []
    for sign, face, limit in zip((1, -1), faces, face_z):
        lacks = [
            x
            for x in targets
            if not any(math.isclose(y + math.copysign(a, x), x) for y, _, a in face)
        ]
        assert all(abs(x) < outer - 1 for x in lacks)
        missing.append([targets.index(x) + 1 for x in lacks])
        proposed.append(
            []
            if mismatch
            else [(x - math.copysign(8, x), limit - sign * 8, 8) for x in lacks]
        )
    old, moved = [], []
    if mismatch:
        old = [b for b in faces[1] if abs(b[0]) < 100]
        assert sorted(b[0] for b in old) == [-90.5, 90.5] and bottom == -421.5
        assert all(math.isclose(b[2], 12.5) for b in old)
        moved = [(s * 52.3, bottom, 12.5) for s in (-1, 1)]
        proposed[1] = [(s * 166.4, face_z[1] + 8, 8) for s in (-1, 1)]
        assert all(
            math.isclose(y + a, edge)
            for (y, z, a), edge in zip((moved[1], proposed[1][1]), inner)
        )
    extra = proposed[0] + proposed[1]
    all_bars = [b for b in bars if b not in old] + moved + extra
    gaps = [
        math.hypot(y - v, z - w) - a - b
        for (y, z, a), (v, w, b) in combinations(all_bars, 2)
    ]
    new_gap = min(
        (
            math.hypot(y - v, z - w) - a - b
            for y, z, a in extra
            for v, w, b in all_bars
            if (y, z) != (v, w)
        ),
        default=None,
    )
    moved_gap = min(
        (
            math.hypot(y - v, z - w) - a - b
            for y, z, a in moved
            for v, w, b in all_bars
            if (y, z) != (v, w)
        ),
        default=None,
    )
    # Clear distance from every ideal straight leg to every bar. Tangency is intended.
    leg_gap = min(
        abs(y - x - math.copysign(hoop / 2, x)) - a - hoop / 2
        for y, _, a in all_bars
        for x in targets
    )
    cover = min(width / 2 - outer, depth / 2 - max(map(abs, face_z))) - hoop
    assert min(gaps) > 0 and leg_gap >= -1e-6 and cover >= float(r["cover_mm"]) - 1e-6
    assert new_gap is None or new_gap >= 25
    assert moved_gap is None or moved_gap >= 25
    assert all(
        min(width / 2 - abs(y), depth / 2 - abs(z)) >= a + float(r["cover_mm"])
        for y, z, a in all_bars
    )
    short = r["id"][:6]
    status = (
        "Open · relocation required · no credit"
        if mismatch
        else "Concept only · no credit"
    )
    data = dict(
        section=short,
        matched_id=r["id"],
        width_mm=width,
        depth_mm=depth,
        hoop_mm=hoop,
        pitch_mm=pitch,
        legs_y=legs,
        top_outer_count=counts[0],
        bottom_outer_count=counts[1],
        top_shortfall=max(0, legs - counts[0]),
        bottom_shortfall=max(0, legs - counts[1]),
        tangent_edges_y_mm=fmt(targets),
        top_unpaired_leg_numbers=fmt(missing[0]),
        bottom_unpaired_leg_numbers=fmt(missing[1]),
        sketch_only_top_D16_y_mm=fmt(b[0] for b in proposed[0]),
        sketch_only_top_D16_z_mm=proposed[0][0][1] if proposed[0] else "",
        sketch_only_bottom_D16_y_mm=fmt(b[0] for b in proposed[1]),
        sketch_only_bottom_D16_z_mm=proposed[1][0][1] if proposed[1] else "",
        relocation_required="YES" if mismatch else "NO",
        original_movable_bottom_D25_y_mm=fmt(b[0] for b in old),
        sketch_only_bottom_D25_y_mm=fmt(b[0] for b in moved),
        relocated_D25_z_unchanged_mm=bottom if mismatch else "",
        relocated_bar_clear_mm=round(moved_gap, 3) if moved_gap is not None else "",
        concept_count=len(extra),
        min_bar_clear_mm=round(min(gaps), 3),
        new_bar_clear_mm=round(new_gap, 3) if new_gap is not None else "",
        straight_leg_cover_min_mm=round(cover, 3),
        status=status,
    )
    svg = [
        f'<svg viewBox="-342 -590 684 1180" role="img" aria-label="Section {short}, top up">',
        f'<rect x="-325" y="{-depth/2}" width="650" height="{depth}" fill="#f0f5f6" stroke="#557280" stroke-width="4"/>',
    ]
    for i, x in enumerate(targets, 1):
        y = x + math.copysign(hoop / 2, x)
        ink = "#ba4729" if any(i in group for group in missing) else "#688095"
        svg.append(
            f'<path d="M{y:.4f} {-face_z[0]}V{-face_z[1]}" stroke="{ink}" stroke-width="{hoop}" opacity=".8"/>'
        )
        svg.append(
            f'<text y="-544" x="{y:.4f}" fill="{ink}" font-size="49" text-anchor="middle">{i}</text>'
        )
    for y, z, a in bars:
        svg.append(
            f'<circle cx="{y:.5f}" cy="{-z:g}" r="{a:g}" fill="#102f45"><title>y {y:.3f}, z {z:g}, Ø{2*a:g}</title></circle>'
        )
    for y, z, a in extra:
        svg.append(
            f'<circle cx="{y:.5f}" cy="{-z:g}" r="8" stroke="#007865" stroke-width="5" stroke-dasharray="8 4" fill="#fff"/>'
        )
    for y, z, a in moved:
        svg.append(
            f'<circle cx="{y:g}" cy="{-z:g}" r="{a:g}" stroke="#7645b2" stroke-width="5" stroke-dasharray="12 5" fill="#fff"><title>Relocation only · y {y:g}, z {z:g}, Ø25</title></circle>'
        )
    svg.append("</svg>")
    lines = []
    for i, face in enumerate(faces):
        label = ["Top", "Bottom"][i]
        inside = sum(0 < abs(z - face[0][1]) < 75 for _, z, _ in bars)
        extra_label = f" + {inside} inside" if inside else ""
        lines.append(
            f"<b>{label}</b> {len(face)} Ø{2*face[0][2]:g}{extra_label}<br>"
            f'Unpaired legs <strong>{fmt(missing[i]) or "none"}</strong>'
        )
        if proposed[i]:
            lines.append(f"Ø16 at y ±{fmt(b[0] for b in proposed[i] if b[0]>0)}")
    if mismatch:
        lines.append(
            f"Move two Ø25 from ±90.5 to ±52.3 at z −421.5. Added Ø16 at z −426.<br>"
            f"Clearance at moved bars {moved_gap:.1f} mm and new bars {new_gap:.1f} mm."
        )
    else:
        lines.append(
            f"{len(extra)} concept bars<br>New clearance ≥ {math.floor(new_gap*10)/10:g} mm"
        )
    levels = {storeys[i] for ids in zones.values() for i in ids}
    members = f"<b>Storeys</b> {ranges(levels)} · " + " ".join(
        f"<b>{label.title()}</b> {ranges(ids)}" for label, ids in zones.items()
    )
    card = f"""<article id="s{short}"><header><b>{short} · 650 × {depth:g}</b><span>{sum(map(len,zones.values()))} zones</span></header>
    <div class="pair">{"".join(svg)}<div>Ø{hoop:g} @ {pitch:g} · {legs} legs<p>{"</p><p>".join(lines)}</p>
    <b>{status}</b></div></div><footer>{members}</footer></article>"""
    return data, card


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Beam supports · Review 61</title>
<style>
*{box-sizing:border-box}body{font:15px/1.42 Segoe UI,Arial,sans-serif;color:#153346;margin:2.5vw;background:#f5f8f9}
h1{margin:0;font-size:1.9em}a,b{color:#065e60}strong{color:#a2351d}p{max-width:104ch}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,356px),1fr));gap:14px}
article{background:white;border:1px solid #cadee3;break-inside:avoid;font-size:14px}
header{background:#e0f0f0;display:flex;justify-content:space-between;font-size:16px}
header,footer,.pair{padding:10px 12px}.pair{display:grid;grid-template-columns:48% 1fr;gap:11px;align-items:center}
svg{display:block;width:100%;max-height:335px}.pair p{margin:.7em 0}footer{border-top:1px solid #d4e0e3;font-size:13px}
@media print{body{margin:0;background:white;font-size:10pt}main{grid-template-columns:1fr 1fr}article,footer{font-size:9pt}svg{max-height:220px}}
</style><body><h1>Beam supports at the hoop legs</h1>
<p><b>40 sections · 770 zones · 416 beams</b> &nbsp; Current sizing table at 9d82ff626. These are geometry checks only.
The six-character section codes link to full matched IDs in <a href="BeamSupports61.csv">the zone table</a>.</p>
<p>Dark circles show the saved bars. The vertical lines assume paired straight hoop legs, numbered left to right.
<strong>Red legs</strong> lack a tangent bar on one or both outer rows. A centre bar cannot support a symmetric pair.
Dashed green circles show possible new Fe550 Ø16 bars. Four middle zones on storey 18 require relocation in this concept.
Dashed purple circles show the suggested positions of two Ø25 bottom bars. Their original positions remain visible in dark blue.
Clearances for this option omit the original pair and count each moved bar once. Review 60 maps beam IDs to storeys.
All dimensions are in mm. Positive z points up and y increases to the right from the section centre.</p>
<p>Inner tangent edges use thirds for four legs or fifths for six. Where one face has enough bars, the sketch follows its nearest inner edges.
Clearance measures the shortest distance between bar surfaces involving an added bar.
The drawings omit bends and hooks. Cover at bends, anchorage, constructability and capacity remain open.
No proposed bar has been adopted or credited. See <a href="https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=83">NBC 105:2025 Annex A §4.1.3, p. 61</a>.</p><main>"""


def main(out):
    """[REF docs/source/docs/validation/20261231_REVIEW61/beam61.py.md]"""
    archived = read("M0Beam60.csv")
    storeys = {int(b["beam"]): int(b["storey"]) for b in archived}
    dimensions = {
        int(b["beam"]): (float(b["width_mm"]), float(b["depth_mm"])) for b in archived
    }
    assert len(archived) == len(storeys) == 750
    mapping = defaultdict(lambda: defaultdict(list))
    for m in read("Map.csv"):
        mapping[m["matched_id"]][m["zone"]].append(int(m["member"]))
    cards, details = [], []
    for r in read("Sections.csv"):
        zones = mapping.get(r["id"])
        if not zones:
            continue
        found = section(r, zones, storeys)
        if found:
            data, card = found
            cards.append((data["relocation_required"] == "NO", data["section"], card))
            for z, ids in zones.items():
                for i in ids:
                    assert dimensions[i] == (data["width_mm"], data["depth_mm"])
                    details.append(dict(beam=i, storey=storeys[i], zone=z, **data))
    assert len(cards) == len({c[1] for c in cards}) == 40
    assert len(details) == len({(r["beam"], r["zone"]) for r in details}) == 770
    assert len({r["beam"] for r in details}) == 416
    assert {
        (r["beam"], r["zone"], r["storey"])
        for r in details
        if r["relocation_required"] == "YES"
    } == {(beam, "MIDDLE", 18) for beam in (316, 326, 544, 549)}
    out.mkdir(exist_ok=True, parents=True)
    html, table = out / "BeamSupports61.html", out / "BeamSupports61.csv"
    if html.exists() or table.exists():
        raise FileExistsError("Use a fresh destination for both files")
    with table.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=details[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            sorted(
                details,
                key=lambda r: (r["beam"], ["START", "MIDDLE", "END"].index(r["zone"])),
            )
        )
    with html.open("x", encoding="utf-8", newline="") as f:
        f.write(
            PAGE + "\n".join(c[2] for c in sorted(cards)) + "</main></body></html>\n"
        )


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Use Python with assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    main(parser.parse_args().out)
