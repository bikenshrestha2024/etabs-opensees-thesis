"""Change only the screened storey 25 link pitches in an isolated copy of common T1.

[REF docs/source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21_links.py.md]
"""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZONES = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_BRACE_SCREEN/Zones.csv"
TABLE_HASH = "f2a12c76d21b9d24331bd0af6c7f3b2bafeacd655a541846e5d0291f1c47d9a5"
ZONES_HASH = "fa09dd6b511d4793f37245462bac9b5e6fa184938a5f7eb044108bc34c6efd72"
FRAME_HASH = "34d7ab7e49513f79ee6ea1c4c265fffc83a054c3d7197089f34d18626ac4cddc"


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reader():
    path = HERE.parent / "20261229_REVIEW40/Frames/frame40.py"
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != FRAME_HASH:
        raise ValueError("Check frame40 section coding before use")
    spec = importlib.util.spec_from_file_location("frame40", path)
    frames = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frames)
    return frames


def _receivers():
    if _hash(ZONES) != ZONES_HASH:
        raise ValueError("Review the B21 receiver selection after a screen change")
    with ZONES.open(encoding="utf-8-sig", newline="") as stream:
        rows = [r for r in csv.DictReader(stream)
                if (float(r["diameter_mm"]), float(r["thickness_mm"]), float(r["share"])) == (406.4, 21., .3)]
    selected = {(r["beam"], r["zone"]): r for r in rows}
    changed = [r for r in rows if float(r["trial_pitch_mm"]) == 75]
    if not (len(selected) == len(rows) == 168 and len(changed) == 74 and len({r["beam"] for r in changed}) == 26
            and all(r["storey"] == "25" for r in changed)
            and all(float(r["trial_pitch_mm"]) in (75., 100.) for r in rows)):
        raise ValueError("Expected 74 B21 zones on 26 storey 25 beams")
    return selected


def _tighten(frames, row, case):
    numeric = ("width_mm", "depth_mm", "fck_MPa", "fy_MPa", "link_mm", "legs_y", "pitch_mm")
    if (row["kind"] != "BEAM" or row["id"] != case["cage"] or tuple(float(row[k]) for k in numeric)
            != (950., 1150., 45., 550., float(case["link_mm"]), float(case["legs"]), 100.)):
        raise ValueError("Common receiver cage differs from the screened section")
    section = ("BEAM", 950., 1150., 45., json.loads(row["fibres_y_z_mm_area_mm2"]),
               *(float(row[k]) for k in ("cover_mm", "link_mm", "pitch_mm", "tie_bar_mm", "legs_y", "legs_z")))
    if frames.ident(frames.signature(section))[:16] != row["id"]:
        raise ValueError("Unexpected receiver fibre or hoop identity")
    new = frames.ident(frames.signature((*section[:7], 75., *section[8:])))[:16]
    return dict(row, id=new, pitch_mm="75.0")


def build(source, target):
    """Create a new adapter Tables directory. [REF docs/source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21_links.py.md]"""
    source, target = Path(source).resolve(), Path(target).resolve()
    if target.exists():
        raise FileExistsError(target)
    if target.is_relative_to(source) or _hash(source / "Digest.json") != TABLE_HASH:
        raise ValueError("Use the reviewed Trial 1 common tables and an independent destination")
    original = json.loads((source / "Digest.json").read_bytes())
    if any(_hash(source / name) != digest for name, digest in original.items()):
        raise ValueError("Trial 1 common table contents changed")
    frames, receivers = _reader(), _receivers()
    sections = {row["id"]: row for row in frames.rows(source / "Sections.csv")}
    places = frames.rows(source / "Map.csv")
    changed = set()
    for row in places:
        key = row["member"], row["zone"]
        if row["kind"] != "BEAM" or key not in receivers:
            continue
        case = receivers.pop(key)
        if case["cage"] != row["matched_id"]:
            raise ValueError(f"Unmatched common cage for {key}")
        if float(case["trial_pitch_mm"]) == 75:
            new = _tighten(frames, sections[row["matched_id"]], case)
            if sections.setdefault(new["id"], new) != new:
                raise ValueError("Conflicting receiver cage IDs")
            row.update(matched_id=new["id"], source="B21", hoop_change="1")
            changed.add(key)
    if receivers or len(changed) != 74:
        raise ValueError("Missing receiver zones")
    used = {r["matched_id"] for r in places}
    target.mkdir(parents=True)
    frames.save(target / "Sections.csv", [row for code, row in sections.items() if code in used])
    frames.save(target / "Map.csv", places)
    (target / "WallAndHeader.json").write_bytes((source / "WallAndHeader.json").read_bytes())
    digest = {name: _hash(target / name) for name in original}
    if digest["WallAndHeader.json"] != original["WallAndHeader.json"]:
        raise ValueError("Wall and coupling beam table changed during copy")
    (target / "Digest.json").write_text(json.dumps(digest, sort_keys=True) + "\n", encoding="utf-8", newline="")
    return dict(changed_zones=len(changed), changed_beams=len({k[0] for k in changed}),
                table_sha256=_hash(target / "Digest.json"), sections=len(used))
