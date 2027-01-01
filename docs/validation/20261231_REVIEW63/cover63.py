"""[REF docs/source/docs/validation/20261231_REVIEW63/cover63.py.md]
Locate the recorded beam cover peaks of the completed T3 Critical Gorkha windows.
Run from the repository root with a new CSV destination and access to the original
completed folders. The earlier Review 63 report check pins the whole history file.
This probe reads only time and the governing segment's two end strain triples at
each saved sample. It checks their values against the pinned materials summary.
"""

import csv
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

PINS = {
    "M1": (
        "ed173e5539f6d6e3404b074a6087f768bb0bebb75a963a106ade56f1f89b4914",
        "b997fbe606f1a55910a7615a9e09cd9b238110b943b5b4e372c7c7035283dcbb",
        "7e83874ac13b067b0da88940bc9709d3ba1d00d59a282ea6ddfb5ef9b0c1f433",
        "860aa90d8bfc5ee320970408e80165f7e0bf21c891b90c338f422bc78ab6ecb0",
    ),
    "M3": (
        "4c16ab0e4a8dd7e12e7a90d00b04c02cdf67745569be779ed6dc2f5a3ae23d5f",
        "c4d4233d0343d510afbe85b0c4577929ec3355c67f40d0b3cd29231495defafa",
        "87d43b6df2c7e40dd75977335bf71afc9242caa3109cee11bdb44f535615b320",
        "c4af5876be314998197fad0ba79c0d471c47314c63e8d115507ff7b78d64db8c",
    ),
}


def _pinned(path, expected):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    return raw


def _f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def _compression(point, eps, kz, ky):
    # Match the float32 operation order in material_states.members.
    y, z = map(_f32, point)
    swing = _f32(_f32(z * abs(ky)) + _f32(y * abs(kz)))
    return _f32(swing - eps)


def _trace(layout):
    run = layout + "_Gorkha_XY_ULS_1"
    root = Path("../outputs/OutriggerBeams/T3/Critical/Runs") / (
        "OutriggerBeamsT3_" + run
    )
    data = root / run / "NONLINEAR_RC/XY"
    finish, state, index, ledger = PINS[layout]
    done = json.loads(_pinned(root / "Finished.json", finish))
    assert done["gate"]["accepted_states"] == {"M1": 3124, "M3": 3122}[layout]
    summary = _pinned(data / "Material_States.csv", state).decode("utf-8-sig")
    beams = [r for r in csv.DictReader(summary.splitlines()) if r["category"] == "BEAM"]
    assert len(beams) == len({r["element"] for r in beams}) == 3300
    low = min(float(r["cover_compression_strain"]) for r in beams)
    (peak,) = (r for r in beams if float(r["cover_compression_strain"]) == low)
    tag = int(peak["element"])
    assert peak["member"] == "287" and tag == 100395
    idx = json.loads(_pinned(data / "Member_History_Index.json", index))
    design = json.loads(_pinned(data / "Designed_Reinforcement_In_Model.json", ledger))
    section = design["frame_section"][str(tag - 100000)]
    (law,) = (x for x in design["layouts"] if x.get("section_tag") == section)
    marker = law["eps_cover_lost"]
    assert marker == 0.006 and law["kind"] == "BEAM"
    assert idx["first_column"] == "time_s" and idx["data"] == "Member_History.f32"
    (group,) = (g for g in idx["groups"] if g["category"] == "BEAM")
    assert len(group["tags"]) == 3300
    member = group["tags"].index(tag)
    group_indices = [i for i, n in enumerate(group["members"]) if n == peak["member"]]
    assert len(group_indices) == 4 and group_indices[0] == member
    columns = group["channels"]
    offset = columns.index("EPS_I")
    assert columns[offset : offset + 6] == [
        "EPS_I",
        "KZ_I",
        "KY_I",
        "EPS_J",
        "KZ_J",
        "KY_J",
    ]
    first = 1 + group["first"] + member * len(columns) + offset
    file = data / idx["data"]
    before = file.stat()
    size = 4 * idx["columns"]
    assert before.st_size == 376 * size and first + 6 <= idx["columns"]
    h = hashlib.sha256()
    samples = []
    last = -1
    with file.open("rb", buffering=0) as f:
        for i in range(376):
            f.seek(i * size)
            clock = f.read(4)
            (time,) = struct.unpack("<f", clock)
            assert last < time <= 7.5
            last = time
            f.seek(i * size + 4 * first)
            strains = f.read(24)
            h.update(clock + strains)
            values = struct.unpack("<6f", strains)
            assert all(map(math.isfinite, values))
            for end, triple in (("I", values[:3]), ("J", values[3:])):
                cover = _compression(law["fibre_points_m"]["COVER"], *triple)
                core = _compression(law["fibre_points_m"]["CORE"], *triple)
                samples.append((cover, time, end, core))
    after = file.stat()
    assert (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
    assert last == 7.5 and samples[0][1] == 0
    cover, at, end, core = max(samples)
    assert f"{-cover:.6g}" == peak["cover_compression_strain"]
    assert f"{-max(v[3] for v in samples):.6g}" == peak["core_compression_strain"]
    times = sorted({v[1] for v in samples if v[0] >= marker})
    assert (f"{times[0]:.6g}" if times else "") == peak["COVER_LOST_s"]
    start = 41.785
    return dict(
        layout=layout,
        beam=peak["member"],
        storey=13,
        element=tag,
        recorder_piece=group_indices.index(member) + 1,
        pieces=len(group_indices),
        end=end,
        samples=376,
        beam_segments=len(beams),
        flagged_segments=sum(bool(r["COVER_LOST_s"]) for r in beams),
        crossing_samples=len(times),
        first_crossing_record_s=round(start + times[0], 6) if times else "",
        peak_interval_s=round(at, 6),
        peak_record_s=round(start + at, 6),
        cover_compression=cover,
        cover_limit=marker,
        cover_ratio=cover / marker,
        same_sample_core_compression=core,
        core_limit=law["eps_cu"],
        same_sample_core_ratio=core / law["eps_cu"],
        readback_sha256=h.hexdigest(),
        history_sha256=done["member_sha256"],
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    results = [_trace(m) for m in PINS]
    with Path(sys.argv[1]).open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(results)
