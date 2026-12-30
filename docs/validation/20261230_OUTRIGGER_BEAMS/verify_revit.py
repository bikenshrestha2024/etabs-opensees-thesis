"""Read back the exact STEP shapes and both Studio receipts for all seven T1 files. Run in the source checkout."""

from pathlib import Path
import re, json, math, hashlib, sys, collections
from zipfile import ZipFile
from types import SimpleNamespace

sys.path.insert(0, str(Path.cwd()))
from components.ui import assignment_geometry as ag, r90_revit as r

if not __debug__:
    raise RuntimeError("Enable assertions")


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def vec(row):
    return tuple(map(float, row.split("((")[1].split("))")[0].split(",")))


def add(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def same(a, b):
    return math.dist(a, b) < 1e-7


def decode(path):
    records = dict(re.findall(r"^#(\d+)=(.*?);$", path.read_text(), re.M))

    def refs(i):
        return re.findall(r"#(\d+)", records[i])

    def pose(p):
        centre, along, across = refs(p)
        return vec(records[centre]), vec(records[along]), vec(records[across])

    def point(p):
        xyz, z, x = pose(p)
        assert z == (0, 0, 1) and x == (1, 0, 0)
        return xyz

    def body(i, base):
        profile, poseid, z = refs(i)
        assert vec(records[z]) == (0, 0, 1)
        start, along, across = pose(poseid)
        length = float(records[i].split(",")[-1][:-1])
        x, y = map(float, records[profile][:-1].split(",")[-2:])
        tube = None
        if records[profile].startswith("IFCCIRCLEHOLLOWPROFILEDEF"):
            tube = y
            x = y = 2 * x
        else:
            assert records[profile].startswith("IFCRECTANGLEPROFILEDEF")
        centre = add(add(base, start), tuple(v * length / 2 for v in along))
        return r.Solid(centre, (x, y, length), along, across, tube)

    rows = {}
    for i, desc in records.items():
        m = re.match(r"IFC\w+\('([^']+)',#5,'[^']*',\$,'([A-Z]+)',#\d+,#\d+,'([^']+)'", desc)
        if not m:
            continue
        guid, kind, key = m.groups()
        _, placement, shape = refs(i)
        story, local = refs(placement)
        base = add(point(refs(story)[1]), point(local))
        (rep,) = refs(shape)
        shapes = [body(j, base) for j in refs(rep)[1:]]
        assert key not in rows
        rows[key] = guid, kind, base[2], shapes
    return rows


def run(trial, folder):
    all_ids = set()
    expected = {
        "M0": (0, 0),
        "M1": (20, 0),
        "M2": (0, 20),
        "M3": (56, 0),
        "M4": (36, 20),
        "M5": (112, 0),
        "M6": (72, 40),
    }
    for layout, counts in expected.items():
        studio = trial / "Studios"
        receipt = read(folder / (layout + ".json"))
        assert receipt["file"] == f"T1_{layout}.ifc"
        summary = None
        for edition, extension in [("Tcl", ".ospj"), ("OpenSeesPy", ".osmodel")]:
            stem = f"Beam_{layout}_{edition}"
            project = read(studio / (stem + ".materials.json"))
            assert project["studio_project_sha256"] == sha(studio / (stem + extension))
            assert project["model_sha256"] == receipt["model_sha256"]
            assert project["linked_config_sha256"] == receipt["config_sha256"]
            groups = project["member_group_counts"]
            assert summary is None or groups == summary
            summary = groups
            assert (
                tuple(sum(v for k, v in groups.items() if k.startswith(t)) for t in ("04 Braces", "05 FVD"))
                == counts
            )
        path = folder / receipt["file"]
        case = trial / "Cases" / layout
        assert (
            sha(path) == receipt["sha256"]
            and sha(case / "OpenSees_Complete_Model_Config_V118.json") == receipt["config_sha256"]
        )
        model = case / "OpenSees_Complete_Model_Data_V118.json"
        assert sha(model) == receipt["model_sha256"]
        native = SimpleNamespace(root=case, model_sha256=sha(model), payload=read(model))
        rows = decode(path)
        ids = {v[0] for v in rows.values()}
        assert len(ids) == len(rows) and ids.isdisjoint(all_ids)
        all_ids.update(ids)
        assert collections.Counter(v[1] for v in rows.values()) == collections.Counter(
            r.FIXED_COUNTS, BRACE=counts[0], FVD=counts[1]
        )
        totals = collections.Counter()
        for thickness in (0.036, 0.055):
            pier = {}
            for part in r.members(native, layout={"legs": counts[1]}, plate=thickness, storey_height_m=ag.LEVELS):
                if (part.level <= 5) != (thickness == 0.055):
                    continue
                if part.kind == "PLATE":
                    pier[part.source] = ag._panels(part)["object_id"]
                if part.kind in ("PLATE", "WALL"):
                    name = ("P-" if part.kind == "PLATE" else "W-") + pier[part.source]
                elif part.kind == "COUPLING":
                    name = "COUPLING-" + ag._panels(part)["object_id"]
                else:
                    name = part.kind + "-" + part.source
                guid, kind, base, bodies = rows.pop(name)
                assert kind == part.kind and math.isclose(base, sum(ag.LEVELS[: part.level - 1]), abs_tol=1e-7)
                for x, y in zip(bodies, part.bodies, strict=True):
                    assert (
                        all(same(getattr(x, k), getattr(y, k)) for k in ("centre", "size", "along", "across"))
                        and x.tube_wall == y.tube_wall
                    ), name
                    totals[kind] += 1
        assert not rows
        print(layout, len(ids), dict(totals), sha(path)[:10])


if __name__ == "__main__":
    trial = Path("../outputs/OutriggerBeams/T1").resolve()
    folder = trial / "Revit"
    with ZipFile(Path(__file__).with_name("Trial1_IFC.zip")) as archive:
        assert len(archive.namelist()) == 14 and archive.testzip() is None
        for layout in range(7):
            for key in (f"M{layout}.json", f"T1_M{layout}.ifc"):
                assert archive.read(key) == (folder / key).read_bytes(), key
    run(trial, folder)
