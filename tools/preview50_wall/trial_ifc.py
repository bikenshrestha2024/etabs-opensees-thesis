"""Separate Revit coordination views of the Trial F beam dimensions.

[REF tools/preview50_wall/README.md]
[REF docs/validation/20261229_TAPER28/Study28/ifc28.py]
"""

import argparse
import csv
import datetime as dt
import hashlib
import os
import re
import runpy
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

EXPORTER = (
    Path(__file__).resolve().parents[2]
    / "docs/validation/20261229_TAPER28/Study28/ifc28.py"
)
STACK = [55, 55, 50, 45, 40] + [36] * 20
SCOPE = "Trial F coordination only. Unsolved geometry. No rebar solids or approval."


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _schedule(path):
    (receipt,) = [
        r for r in _rows(path.with_name("Done.csv")) if r["file"] == path.name
    ]
    _check(
        receipt["layout"] == "M5" and receipt["sha256"] == _sha(path),
        "Unverified schedule",
    )
    groups = defaultdict(dict)
    for r in _rows(path):
        if r["trial"] == "F":
            key, zone = "BEAM-" + r["beam"], r["zone"]
            _check(
                r["layout"] == "M5"
                and zone in ("START", "MIDDLE", "END")
                and zone not in groups[key],
                "Unexpected or duplicate zone",
            )
            groups[key][zone] = tuple(float(r[k]) for k in ("level_m", "b_mm", "h_mm"))
    _check(
        len(groups) == 66 and sum(map(len, groups.values())) == 184,
        "Incomplete trial F",
    )
    for key, zones in groups.items():
        _check(len(set(zones.values())) == 1, "Tapered beam " + key)
    return groups


def _beam(part, zones, writer):
    (body,) = part.bodies
    level, width, depth = next(iter(zones.values()))
    x, y, z = body.centre
    dx, dy, dz = body.size
    _check(abs(z + dz / 2 - level) < 1e-7 and max(dx, dy) == 6.0, "Unmatched beam axis")
    old = round(1000 * min(dx, dy)), round(1000 * dz)
    changed = (width, depth) != old
    if changed:
        _check(
            (width, depth) == (1250, 1250)
            and part.level in (13, 25)
            and set(zones) == {"START", "MIDDLE", "END"},
            "Unexpected receiver",
        )
        size = (6.0, 1.25, 1.25) if dx > dy else (1.25, 6.0, 1.25)
        section = "x".join(str(round(d * 1000)) for d in size) + " mm XYZ"
        part = replace(
            part, section=section, bodies=(writer.box((x, y, level - 0.625), size),)
        )
    else:
        _check(old == (650, 1050), "Unexpected bar-only beam")
    return part, {
        "storey": part.level,
        "level_m": level,
        "old_b_mm": old[0],
        "old_h_mm": old[1],
        "b_mm": int(width),
        "h_mm": int(depth),
        "zones": "|".join(zones),
        "geometry_changed": int(changed),
    }


def _model(lib, tag, epoch):
    model = lib["r"].Ifc(tag, storey_height_m=lib["LEVELS"])
    # Bind time to the receipt for this revision, so repeated exports with the same inputs match.
    model.now = dt.datetime.fromtimestamp(epoch, dt.UTC)
    model.lines[4] = re.sub(r",\d+\);$", f",{epoch});", model.lines[4])
    return model


def _finish(model):
    tag = model.layout
    return (
        model.finish()
        .replace("R90_" + tag + "_P25.ifc", tag + ".ifc")
        .replace("OpenSees R90 geometry", "OpenSees Depth650 geometry")
        .replace("'R90'", "'Depth650'")
        .replace("R90 " + tag, tag)
    )


def _verify(text, mapping, model, expected):
    """Read back the rectangular extrusions in the pinned Study28 writer's STEP layout."""
    entities = re.findall(r"^#(\d+)=", text, re.MULTILINE)
    _check(
        len(set(entities)) == len(entities)
        and set(entities) == set(re.findall(r"#(\d+)", text)),
        "Broken STEP references",
    )
    _check(text.count("IFCBUILDINGSTOREY(") == 25, "Storey count")
    rows = text.splitlines()
    tags = {}
    totals = Counter()
    for i, line in enumerate(rows):
        match = re.search(
            r"=IFC\w+\('([^']+)',#5,'[^']*',\$,'([A-Z]+)',#\d+,#\d+,'([^']+)'", line
        )
        if match:
            guid, kind, key = match.groups()
            _check(key not in tags, "Duplicate IFC tag")
            tags[key] = guid
            totals[kind] += 1
            if key in mapping:
                row = mapping[key]
                _check(
                    guid == row["global_id"] and kind == "BEAM",
                    "Incorrect IFC identity",
                )
                dims = re.fullmatch(
                    r"#\d+=IFCRECTANGLEPROFILEDEF\(.AREA.,\$,#\d+,([\d.]+),([\d.]+)\);",
                    rows[i - 10],
                )
                depth = float(rows[i - 9].split(",")[-1].removesuffix(");"))
                bottom = float(rows[i - 14].split(",")[-1].removesuffix("));"))
                _check(
                    dims
                    and sorted(map(float, dims.groups())) == [row["b_mm"] / 1000, 6.0]
                    and depth == row["h_mm"] / 1000,
                    "Incorrect exported section",
                )
                level = row["storey"]
                _check(
                    abs(model.level_z[level - 1] + bottom + depth - row["level_m"])
                    < 1e-7,
                    "Beam top moved",
                )
    _check(
        set(mapping) <= tags.keys()
        and len(set(tags.values())) == len(tags)
        and totals == expected,
        "Incomplete IFC inventory",
    )
    return set(tags.values())


def _export(source, schedule, target):
    _check(
        not target.exists() and not target.resolve().is_relative_to(source.resolve()),
        "Choose a new output folder outside the original IFC set",
    )
    _check(
        _sha(EXPORTER)
        == "99b28e374f0e26ee9d44f070613d52c62b3a92508d20a0d377ed180c843e6252",
        "Unexpected Study28 exporter",
    )
    lib = runpy.run_path(str(EXPORTER))
    data = lib["read_snapshot"]()
    groups = _schedule(schedule)
    originals = {
        r["layout"]: r for r in _rows(source / "IFC.csv") if r["profile"] == "Preview50"
    }
    inputs = []
    for n in range(7):
        layout = f"M{n}"
        path = source / f"Preview50_{layout}.ifc"
        _check(_sha(path) == originals[layout]["sha256"], "Changed source IFC")
        inputs.append((layout, path))
    index, changed, ids = [], [], set()
    pending = {}
    for n, (layout, path) in enumerate(inputs):
        original = path.read_text(encoding="ascii")
        stamp = int(re.search(r"IFCOWNERHISTORY.*,(\d+)\);", original).group(1))
        base = _model(lib, path.stem, stamp)
        trial = _model(lib, "TrialF_" + layout, int(schedule.stat().st_mtime))
        results = {}
        for part in lib["parts"](data, layout, STACK, []):
            base.add(part)
            if part.key in groups:
                part, record = _beam(part, groups[part.key], lib["r"])
                results[part.key] = dict(
                    layout=layout,
                    beam=part.key[5:],
                    ifc_tag=part.key,
                    global_id=trial.add(part),
                    **record,
                )
            else:
                trial.add(part)
        _check(_finish(base) == original, "Drawing differs from archived " + path.name)
        counts = Counter(r["storey"] for r in results.values() if r["geometry_changed"])
        _check(
            counts == {13: 28, 25: 28} and results.keys() == groups.keys(),
            "Receiver mismatch",
        )
        expected = Counter(lib["r"].FIXED_COUNTS)
        expected.update(
            BRACE=[0, 20, 0, 56, 36, 112, 72][n], FVD=[0, 0, 20, 0, 20, 0, 40][n]
        )
        text = _finish(trial).replace(
            f"'{trial.layout}'", f"'{trial.layout} COORDINATION ONLY'"
        )
        current = _verify(text, results, trial, expected)
        _check(ids.isdisjoint(current), "Repeated GlobalId across layouts")
        ids.update(current)
        file = trial.layout + ".ifc"
        pending[file] = text.encode("ascii")
        changed.extend(results.values())
        index.append(
            {
                "layout": layout,
                "file": file,
                "objects": len(current),
                "beams": expected["BEAM"],
                "receivers": sum(counts.values()),
                "chs": expected["BRACE"],
                "fvd": expected["FVD"],
                "plates": expected["PLATE"],
                "sha256": hashlib.sha256(pending[file]).hexdigest(),
                "source_sha256": originals[layout]["sha256"],
                "schedule_sha256": _sha(schedule),
                "scope": SCOPE,
            }
        )
        print(
            layout,
            len(current),
            "products,",
            sum(counts.values()),
            "receivers",
            flush=True,
        )
    target.mkdir(parents=True)
    for name, raw in pending.items():
        (target / name).write_bytes(raw)
        _check((target / name).read_bytes() == raw, "IFC readback failed")
    _write(target / "IFC.csv", index)
    _write(target / "BeamMap.csv", changed)
    _write(
        target / "Hashes.csv",
        [
            {"file": p.name, "bytes": p.stat().st_size, "sha256": _sha(p)}
            for p in sorted(target.iterdir())
        ],
    )


if __name__ == "__main__":
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("schedule", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    _export(args.source, args.schedule, args.target)
