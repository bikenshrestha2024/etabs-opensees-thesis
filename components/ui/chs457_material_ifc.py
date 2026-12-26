"""Material comparison for the CHS457 IFC2X3 coordination exports.
[REF docs/source/components/ui/chs457_material_ifc.py.md]
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

from components.nbc105.p28_linear import NAMES, require, sha256_file
from components.ui.r90_revit import guid

GRADES = {
    "WALL": "M60",
    "BEAM": "M45",
    "COLUMN": "M45",
    "SLAB": "M45",
    "COUPLING": "M45",
    "PLATE": "Steel P28",
}
ENTITY = {
    "BEAM": "BEAM",
    "COUPLING": "BEAM",
    "SLAB": "SLAB",
    "COLUMN": "COLUMN",
    "WALL": "WALL",
    "PLATE": "PLATE",
    "FVD": "BUILDINGELEMENTPROXY",
    "BRACE": "MEMBER",
}
MEMBER = re.compile(
    r"^(#\d+)=IFC("
    + "|".join(sorted(set(ENTITY.values())))
    + r")\('([^']+)',#5,'[^']*',\$,'([^']+)',#\d+,#\d+,'([^']+)'(?:,\.\w+\.)?\);$",
    re.MULTILINE,
)
END = "ENDSEC;\nEND-ISO-10303-21;"


def _pair(row, by_tag):
    tag = "P" + row["member"][1:]
    steel = by_tag.get(tag)
    require(
        row["family"] == "WALL"
        and row["member"].startswith("W")
        and row["section"] == "600 incl centre plate"
        and steel
        and steel["family"] == "PLATE"
        and steel["section"] == "Steel 28 mm"
        and row["model_objects"] == steel["model_objects"]
        and row["storey"] == steel["storey"],
        "unmatched P28",
    )
    return tag


def _members(text, rows):
    by_tag = {r["member"]: r for r in rows}
    ids = {}
    for ref, kind, gid, family, tag in MEMBER.findall(text):
        require(
            tag in by_tag
            and tag not in ids
            and family == by_tag[tag]["family"]
            and kind == ENTITY.get(family)
            and gid == by_tag[tag]["global_id"],
            "member assignment",
        )
        ids[tag] = ref
    require(
        len(rows) == len(set(ids.values())) == len({r["global_id"] for r in rows}),
        "identifier coverage",
    )
    return ids


def _properties(name, groups, start):
    append = []

    def entity(body):
        ref = f"#{start + len(append)}"
        append.append(f"{ref}={body};")
        return ref

    for grade, parts in sorted(groups.items()):
        domain = f"CHS457/Net60/{name}/{grade}"
        values = {
            "Study": "CHS457 Net60 linear sensitivity",
            "Status": "Coordination only, no construction approval",
            "MaterialReference": grade,
        }
        if grade == "M60":
            values["Section"] = "286 mm + central 28 mm steel + 286 mm"
        if grade == "Steel P28":
            values["Section"] = "Centred 28 mm plate"
            values["Connections"] = "Connector and foundation development open"
        mat = entity(f"IFCMATERIAL('{grade}')")
        fields = [
            entity(f"IFCPROPERTYSINGLEVALUE('{key}',$,IFCLABEL('{value}'),$)")
            for key, value in values.items()
        ]
        pset = entity(
            f"IFCPROPERTYSET('{guid(domain + '/pset')}',#5,'CHS457_Trial',$,({','.join(fields)}))"
        )
        # A single relationship for each property definition. Line breaks
        # between STEP references keep each fragment short.
        batch = ",\n".join(
            ",".join(parts[i : i + 40]) for i in range(0, len(parts), 40)
        )
        for kind, target in (
            ("IFCRELASSOCIATESMATERIAL", mat),
            ("IFCRELDEFINESBYPROPERTIES", pset),
        ):
            rid = guid(f"{domain}/{kind}")
            entity(f"{kind}('{rid}',#5,$,$,({batch}),{target})")
    return "\n".join(append)


def _wall_properties(name, ids, schedule, first):
    items = []

    def entity(body):
        ref = f"#{first + len(items)}"
        items.append(f"{ref}={body};")
        return ref

    require(
        len(schedule) == 225 and {n for n in ids if n.startswith("W")} == set(schedule),
        "IFC pier schedule mismatch",
    )
    for tag, row in schedule.items():
        domain = f"CHS457/Net60/{name}/{tag}/bars"
        values = {
            "Pier": row["pier"],
            "HorizontalEachFace": f"D{row['horizontal_mm']} at {row['horizontal_pitch_mm']} mm",
            "VerticalWebEachFace": f"D{row['vertical_mm']:g} at {row['vertical_pitch_mm']:g} mm",
            "BoundaryEachEnd": f"{row['end_bars']} D{row['end_diameter_mm']} per {row['zone_mm']} mm zone",
            "TrialHoop": f"D{row['hoop_mm']} at {row['hoop_pitch_mm']} mm",
            "ShortPier": str(row["short_pier"]),
            "AbovePracticalRatio": str(row["over_practical_4pct"]),
            "NetShear": row["net_status"],
            "Status": "OPEN. Proposed schedule only. Verify anchorage, edge bars and clearances.",
        }
        require(
            all(re.fullmatch(r"[a-zA-Z0-9_ .,-]+", s) for s in values.values()),
            "IFC label",
        )
        fields = [
            entity(f"IFCPROPERTYSINGLEVALUE('{k}',$,IFCLABEL('{s}'),$)")
            for k, s in values.items()
        ]
        pset = entity(
            f"IFCPROPERTYSET('{guid(domain)}',#5,'CHS457_WebTrial',$,({','.join(fields)}))"
        )
        entity(
            f"IFCRELDEFINESBYPROPERTIES('{guid(domain + '/link')}',#5,$,$,({ids[tag]}),{pset})"
        )
    return "\n".join(items)


def _schedule(study):
    from components.nbc105.p28_linear import rows

    source = study / "Recheck/Horizontal_Piers.csv"
    if not source.is_file():
        return {}
    data = {}
    for r in rows(source):
        line, _, interval = r["pier"].split("_")
        start = int(interval[1:].split("-")[0])
        tag = f"W{int(r['storey']):02d}-{line}-{start}"
        data[tag] = {
            **r,
            "vertical_mm": float(r["vertical_mm"]),
            "vertical_pitch_mm": float(r["vertical_pitch_mm"]),
        }
    require(len(data) == 225, "IFC bar register")
    return data


def _variant(folder, name, manifest, schedule=None):
    title = f"Common_{name}"

    def checked(suffix):
        path = folder / (title + suffix)
        require(sha256_file(path) == manifest["files"][path.name], "source hash")
        return path

    info = manifest["layouts"][name]
    text = checked(".ifc").read_text(encoding="ascii")
    with checked("_members.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    counts = Counter(r["family"] for r in rows)
    require(
        len(rows) == info["objects"]
        and counts
        == Counter(
            WALL=225,
            PLATE=225,
            BEAM=750,
            COLUMN=450,
            COUPLING=100,
            SLAB=350,
            BRACE=info["braces"],
            FVD=info["legs"],
        ),
        "CHS457 family count",
    )
    require(
        "FILE_SCHEMA(('IFC2X3'))" in text
        and "#5=IFCOWNERHISTORY(" in text
        and "IFCMATERIAL(" not in text
        and text.count(END) == 1,
        "source schema",
    )
    by_tag = {r["member"]: r for r in rows}
    ids = _members(text, rows)
    paired = {r["member"]: _pair(r, by_tag) for r in rows if r["family"] == "WALL"}
    require(
        len(set(paired.values())) == 225
        and Counter(int(by_tag[key]["storey"]) for key in paired)
        == Counter({i: 9 for i in range(1, 26)}),
        "wall pairing",
    )
    paired.update({v: k for k, v in paired.items()})
    groups = {}
    for r in rows:
        tag = r["member"]
        grade = GRADES.get(r["family"])
        if grade:
            groups.setdefault(grade, []).append(ids[tag])
        r.update(
            trial_material=grade or "Unchanged",
            companion=paired.get(tag, ""),
            status="LINEAR TRIAL",
        )
    require(
        {k: len(v) for k, v in groups.items()}
        == {"M45": 1650, "M60": 225, "Steel P28": 225},
        "grade count",
    )
    # Source profiles, placements, entity numbers and product GUIDs remain intact.
    filename = f"Net60_{name}.ifc"
    old = f"CHS457_{name}_P28"
    require(
        text.count(f"'{old}'") == 2 and text.count(f"FILE_NAME('{title}.ifc'") == 1,
        "header",
    )
    text = text.replace(f"FILE_NAME('{title}.ifc'", f"FILE_NAME('{filename}'").replace(
        f"'{old}'", f"'{old}_Net60_trial'"
    )
    start = max(map(int, re.findall(r"^#(\d+)=", text, re.MULTILINE))) + 1
    result = text.replace(END, _properties(name, groups, start) + "\n" + END)
    if schedule:
        first = max(map(int, re.findall(r"^#(\d+)=", result, re.MULTILINE))) + 1
        result = result.replace(
            END, _wall_properties(name, ids, schedule, first) + "\n" + END
        )
    return filename, result, rows


def _index():
    items = "".join(
        f'<tr><th scope="row">{name}</th><td><a href="Net60_{name}.ifc">IFC model</a></td>'
        f'<td><a href="Net60_{name}.csv">Materials and IDs</a></td><td><a href="../Common_{name}_contacts.csv">Contact register</a></td></tr>'
        for name in NAMES
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CHS457 · M60 wall trial</title>
<style>body{{max-width:860px;margin:4vh auto;padding:0 16px;font:16px/1.55 Segoe UI,sans-serif;color:#17344a}}
h1{{font-size:1.75rem}}table{{width:100%;text-align:left;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid #c5d6df}}
thead{{background:#e5f1f4}}a{{color:#005976}}aside{{border-left:4px solid #b26920;background:#fff4df;padding:12px}}</style>
<a href="../index.html">Back to M45 and the Studio projects</a>
<a href="../../CHS457/index.html#wall-bars">Wall reinforcement and reactions</a>
<h1>CHS457 · M60 wall trial</h1>
<p><strong>Linear study only.</strong> Each layout has 225 M60 wall objects. Two 286 mm concrete leaves enclose one centred 28 mm plate.
The 750 beams, 450 columns, 350 slab objects and 100 coupling beams retain M45. Brace geometry and damper axes remain unchanged.</p>
<p>In Revit, use Insert → Link IFC. Choose one layout. The M45 and M60 files share product IDs and geometry. Replace the prior link to avoid duplicate members. Check CHS457_WebTrial on each wall for proposed bar spacing and open items. No rebar solids are included. Check CHS457_Trial or look up the GlobalId in the register to verify assignments.</p>
<table><thead><tr><th>Layout</th><th>Revit</th><th>Schedule</th><th>Source geometry</th></tr></thead><tbody>{items}</tbody></table>
<h2>Foundation and anchorage</h2>
<aside>The <a href="../Trial_ends_and_base.ifc">separate trial overlay</a> contains the original 2,400 mm extension proposal, nine base plates, 7,776 stud positions and 550 beam-end envelopes.
The original foundation detail remains unresolved. M60 refers to wall concrete only. Raft grade, embedment and reinforcement are unverified.
The overlay omits the raft, bends, welds and wall studs above grade. Use the common origin if checking envelopes.
No new connection geometry has been approved.</aside></html>"""


def build(study: Path):
    """Write separate coordination variants. [REF docs/source/components/ui/chs457_material_ifc.py.md]"""
    source = Path(study) / "REPORTS" / "ALL_LAYOUTS" / "Revit"
    target = source / "Net60"
    manifest = json.loads((source / "Revit.json").read_bytes())
    require(set(manifest["layouts"]) == set(NAMES), "study")
    require(not target.is_symlink() and not target.is_junction(), "output location")
    target.mkdir(exist_ok=True)
    files = {}

    def register(path):
        files[path.name] = sha256_file(path)

    schedule = _schedule(study)
    for name in NAMES:
        model, text, rows = _variant(source, name, manifest, schedule)
        paths = [target / model, (target / model).with_suffix(".csv")]
        paths[0].write_text(text, encoding="ascii", newline="\n")
        with paths[1].open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        for path in paths:
            register(path)
    index = target / "index.html"
    index.write_text(_index(), encoding="utf8", newline="\n")
    register(index)
    (target / "Net60.json").write_text(
        json.dumps(
            {
                "files": files,
                "source_ifc": {
                    name: manifest["files"][f"Common_{name}.ifc"] for name in NAMES
                },
            },
            indent=2,
        ),
        encoding="ascii",
    )
    return index
