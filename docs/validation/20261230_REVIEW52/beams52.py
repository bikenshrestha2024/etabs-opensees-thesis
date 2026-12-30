"""Check common-beam schedules and B21 receiver limits offline on saved evidence.

[REF docs/source/docs/validation/20261230_REVIEW52/beams52.py.md]
"""
from collections import Counter, defaultdict
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Keep verification enabled")
for var in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_OUTRIGGER_BEAMS"))
import brace_sensitivity as br
import brace21_links as links

PUBLIC = br.SOURCE.parent.parent
CASES = [f"M{k}" for k in range(7)]
# Common cage reassessments. Setup's design hashes reference the prior selection.
LINEAR = [
    "dececdebf705b46966ac8b10f62ddb6a21caddbe1c70c1605943d388f784914b",
    "5c39db2ecde592ea8f87a9fa56d2997b93aad432d077380e4a85f1b150cc0d3d",
    "84f3dd36b6225a3386d0be80b39a1209fbf46b686a07a95ace10a6ddf445a94f",
    "50a360665f288b992611d871bb68baf2c9d8ec0ce412a823e1383cf9fd22786c",
    "6a44d06bef4e2b2ae9ed3cbdf3f7a71ea35a3de5ecfeb69c98b11acce343fb6a",
    "995ced998d098c1edb832910dfe7d3b4b66f0a20e02ca704a55105721d59cbc4",
    "8e92f19493acd899b9541022bf210a5da070d81246cae0f0315f43a64068adec",
]


def checked(path, pin):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pin, path
    if path.suffix == ".json":
        return json.loads(raw)
    return list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))


def save(path, data):
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def mapped(design):
    beams = [row for row in design["frame_map"] if row["kind"] == "BEAM"]
    result = {(row["member"], row["zone"]): row for row in beams}
    tags = [k for row in beams for k in row["indices"]]
    assert len(beams) == len(result) == 1778 and len(tags) == len(set(tags)) == 3300
    return result


def levels(outputs):
    root = outputs / br.STUDY
    setup = checked(root / "Setup.json", "c2ac86ae70bb83667faeadcd13aa6ac6a445827dc53548c9ab3eda8634a0f28e")
    assert setup["table_sha256"] == links.TABLE_HASH
    base = checked(PUBLIC / "TRIAL1_M0_M6/Beams.csv",
                   "767eced937083dca81c9bc40b1ae40f6d31e25134d1c35ab942ba768990683a9")
    published = {(row["beam"], row["zone"]): row for row in base}
    assert len(base) == len(published) == 1778
    by_level, sizes, cages = defaultdict(list), defaultdict(dict), {}
    for layout, pin in zip(CASES, LINEAR, strict=True):
        raw = checked(root / f"Linear/T1_{layout}_AISC.json", pin)
        assert raw["name"] == "T1_" + layout and raw["share"] == .3
        folder = root / "Bars" / layout
        receipt = json.loads((folder / "Verified.json").read_bytes())
        assert receipt["layout"] == layout and receipt["verified_commands"]
        design = checked(folder / "Reinforcement_Design.json", receipt["sha256"]["Reinforcement_Design.json"])
        assert setup["cases"][layout]["model_sha256"] == raw["model_sha256"] == design["model_sha256"]
        zones = mapped(design)
        rows = {(r["beam"], r["zone"]): r for r in raw["beams_present_bars"]}
        assert rows.keys() == zones.keys() == published.keys() and len(raw["beams_present_bars"]) == len(rows)
        for k, row in rows.items():
            assert zones[k]["matched_id"] == row["cage"]
            cage = design["sections"][row["cage"]]
            assert cages.setdefault(k, cage) == cage
            size = tuple(int(float(cage[x])) for x in ("width_mm", "depth_mm"))
            z, beam = row["z_m"], row["beam"]
            assert sizes[z].setdefault(beam, size) == size
            saved = published[k]
            assert z == float(saved["z_m"]) and row["use"] == float(saved[layout])
            assert row["use"] == max(row["bending_use"], row["hoop_use"])
            assert (row["use"] > 1) == bool(row["reason"])
            assert float(saved["largest"]) == max(float(saved[l]) for l in CASES)
            by_level[z].append(dict(row, layout=layout))
    assert len(by_level) == 25 and sum(map(len, by_level.values())) == 12446
    result = []
    for level, (z, rows) in enumerate(sorted(by_level.items()), 1):
        assert z == round(4 * level - .2 * (level >= 13) - .2 * (level == 25), 1)
        tally = Counter(sizes[z].values())
        assert sum(tally.values()) == 30
        words = ", ".join(f"{w} × {d} ({cnt})" for (w, d), cnt in sorted(tally.items()))
        def peak(key):
            return max(rows, key=lambda row: row[key])
        bend, hoop, top = map(peak, ("bending_use", "hoop_use", "use"))
        result.append(dict(storey=level, z_m=z, beams=30, zones=len(rows)//7, checks=len(rows), sizes=words,
                           bending=bend["bending_use"], hoop=hoop["hoop_use"], use=top["use"],
                           layout=top["layout"], beam=top["beam"], zone=top["zone"],
                           governs="Hoop" if top["hoop_use"] > top["bending_use"] else "Bending",
                           bending_case=bend["case"], bending_layout=bend["layout"],
                           bending_beam=bend["beam"], bending_zone=bend["zone"],
                           hoop_layout=hoop["layout"], hoop_beam=hoop["beam"], hoop_zone=hoop["zone"],
                           **{l: max(r["use"] for r in rows if r["layout"] == l) for l in CASES},
                           over=sum(r["use"] > 1 for r in rows)))
    return result, cages


def receivers(outputs, checks, common):
    checked(br.SOURCE, "0f4d7255912f61b190a788f05f7c9e253add6098a7c7ae03e02cdae17b7a4ded")
    span, zones, cages = br.read_inputs(outputs)
    assert all(common[k] == cage for k, cage in cages.items())
    b21 = checked(outputs / "OutriggerBeams/B21/Nonlinear/Bars/Reinforcement_Design.json",
                  "f32a7a7ff8f229f51a75ec1bce50821133b0cf420ee1c80c34f24905fd5cfefb")
    changed = set()
    for key, item in mapped(b21).items():
        before, after = common[key], b21["sections"][item["matched_id"]]
        if before != after:
            assert key in cages and float(before["pitch_mm"]) == 100 and float(after["pitch_mm"]) == 75
            assert after == dict(before, id=after["id"], pitch_mm=after["pitch_mm"])
            changed.add(key)
    assert len(changed) == 74 and len({b for b, z in changed}) == 26 and all(span[b]["storey"] == "25" for b, z in changed)
    raw = checked(links.ZONES, links.ZONES_HASH)
    saved = {(int(r["thickness_mm"]), float(r["share"]), r["beam"], r["zone"]): r
             for r in raw if float(r["diameter_mm"]) == 406.4 and int(r["thickness_mm"]) in (20, 21)}
    assert len(saved) == 4 * len(zones) == 672
    data = defaultdict(list)
    for share in (.3, 0.):
        for wall in (20, 21):
            for row in br.screen(span, zones, cages, (406.4, wall), share):
                beam, z = row["beam"], row["zone"]
                expected = saved[wall, share, beam, z]
                for name, value in row.items():
                    if isinstance(value, (str, bool)):
                        assert str(value) == expected[name]
                    else:
                        assert math.isclose(value, float(expected[name]), rel_tol=1e-10)
                # Keep the actual installed links unchanged when residual compression is set to zero.
                pitch = 75 if wall == 21 and (beam, z) in changed else 100
                if share == .3:
                    assert row["trial_pitch_mm"] == pitch
                factor = pitch / 100
                data[beam, wall, share].append(dict(row, link=row["link_area_dc"]*factor,
                                                     outer=row["outer_leg_dc"]*factor, spacing=row["pitch_dc"]*factor))
    pairs = checked(checks / "BracePairs.csv", "3cef6257056d7304da643ccb3385f09df0894bea4cd2f657400627ebc5bc6c25")
    members = checked(checks / "Members.csv", "a52bcb1b36d22471459ec2883ebab617bce56ece55ff51aa975a63cef72e07de")
    m = {(r["member"], r["key"]): r for r in members if r["family"] == "Beam"}
    assert len(pairs) == 56 and {p["beam"] for p in pairs} == span.keys()
    result = []
    for p in pairs:
        beam = p["beam"]
        geo = span[beam]
        assert p["storey"] == geo["storey"] and p["model"] == "B21"
        ch = [z for z in br.ZONES if (beam, z) in changed]
        row = dict(storey=geo["storey"], beam=beam, clear_m=float(geo["clear_m"]),
                   depth_limit_mm=float(geo["depth_limit_mm"]), width_mm=950, depth_mm=1150,
                   zones75=len(ch), zones75_list=" ".join(ch))
        for share in (.3, 0.):
            for wall in (20, 21):
                group = data[beam, wall, share]
                assert len(group) == 3
                suffix = f"{wall}_{round(share*100)}"
                for label, col in (("flex", "flexure_dc"), ("link", "link"), ("stress", "stress_dc"),
                                   ("outer", "outer"), ("pitch", "spacing")):
                    row[label + suffix] = max(q[col] for q in group)
                row["use" + suffix] = max(row[k + suffix] for k in ("flex", "link", "stress", "outer", "pitch"))
                if wall == 21 and share == .3:
                    row["link21_before"] = max(q["link_area_dc"] for q in group)
        row.update(b21_down_kN=float(p["down_kN"]), record_s=float(p["time_s"]),
                   b21_shear=float(m[beam, "beam_shear"]["ratio"]),
                   b21_shear_torsion=float(m[beam, "beam_shear_torsion"]["ratio"]),
                   b21_yield_ref=float(m[beam, "beam_yield"]["ratio"]))
        result.append(row)
    return sorted(result, key=lambda r: (int(r["storey"]), int(r["beam"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    outputs, dest = args.outputs.resolve(), args.destination.resolve()
    assert not dest.is_relative_to(outputs / "OutriggerBeams")
    paths = [dest / name for name in ("BeamLevels.csv", "Receivers.csv")]
    assert all(not p.exists() for p in paths)
    floors, installed = levels(outputs)
    ends = receivers(outputs, outputs / "Study52/Checks", installed)
    assert not any(name.startswith("openseespy") for name in sys.modules)
    dest.mkdir(exist_ok=True, parents=True)
    for path, rows in zip(paths, (floors, ends), strict=True):
        save(path, rows)
        print(path.name, len(rows))
