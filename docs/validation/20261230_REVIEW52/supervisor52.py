"""Make or verify the B21 supervisor pair offline. No edits to the original reports.

Only text in word/document.xml or xl/sharedStrings.xml changes. The input
hashes bind the manually reviewed Gorkha reports. Their response tables and
figures contain no raw ground accelerations. Figure 44 shows a marked interval.
[REF docs/source/docs/validation/20261230_REVIEW52/supervisor52.py.md]
"""
import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

out = Path(__file__).resolve().parents[4] / "outputs"
source = out / "OutriggerBeams/B21/Report"
review = out / "Study52/Review"
job = "OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"
closed = source.parent / "Nonlinear/Runs" / job
originals = {
    "xlsx": "cc8dae5e133539dea90ab4f5be289af3c4a69310aa924ba15068966e469150c3",
    "docx": "56b43d9aa871a6fe61e9ab9b256625a0d7c44ea0ba04adb09e6f67247ddbcf2e",
}
parts = {"xlsx": "xl/sharedStrings.xml", "docx": "word/document.xml"}
changes = {
    "The run holds the first 7.5 s only. Later shaking can give higher values.":
        "Only 41.785–49.285 s was simulated. Response times start at 0 s.",
    "Beams, columns, walls, coupling beams, braces and dampers are nonlinear.":
        "Beams, columns, walls, coupling beams and braces are nonlinear. M5 has no dampers.",
    "The braces and dampers end on rigid floors.":
        "The braces end on rigid floors.",
    "Take it from the horizontal parts of the brace and damper forces.":
        "Take it from the horizontal components of the brace forces.",
}
headings = {
    "xlsx": {
        "M5 nonlinear time history": "M5 B21 · Supervisor output · No FVD",
        "Gorkha XY, ULS, nonlinear RC model, trial, 41.785 to 49.285 s of the record. "
        "Research result. A finished solution is not a design approval.":
            "Gorkha XY · ULS · 41.785–49.285 s · Times from interval start · "
            "Research trial only · See Review 52 for member checks.",
        "Time reached": "Interval length",
        "of 322.94 s": "322.94 s record",
    },
    "docx": {
        "M5 nonlinear time history report": "M5 B21 · Supervisor report",
        "Gorkha XY, ULS, nonlinear RC model, trial, 41.785 to 49.285 s of the record.":
            "Gorkha XY · ULS · Nonlinear RC trial · 41.785–49.285 s · No FVD. "
            "Times start at the beginning of the interval. See Review 52 for member checks.",
    },
}
private = re.compile(rb"(?i)(?:\b[a-z]:[\\/]|file:|\\\\|\busers[/\\]|\.at2\b|/home/|/users/|[a-z]:%5c)")


def check(ok, name):
    if not ok:
        raise ValueError(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect_run():
    ident = (closed / "Identity.json").read_bytes()
    receipt = (closed / "Finished.json").read_bytes()
    check(digest(ident) == "491554e12702f4e7b0484351ef4a05695126ebd33450f743a5be02dc70b10ad0", "identity")
    check(digest(receipt) == "9670b0851d72da87b527358b6d0c2e43bbd919fd1878d81d09139eee27f031ce", "finish")
    plan = json.loads(ident)["job"]["plan"]
    gate = json.loads(receipt)["gate"]
    check(plan["start_s"] == 41.785 and plan["duration_s"] == 7.5 and plan["cd"] is None and
          gate["accepted_states"] == 3128 and gate["status"] == "TRUNCATED_DIAGNOSTIC", "interval")
    meta = (source / "Run_Report.json").read_bytes()
    check(digest(meta) == "f8c49387ad0a5653d29ba32a58c074b13e655cf59f5101d3454c3f6c55fa986c", "report")
    check(json.loads(meta)["design_acceptance"] == "NOT_VERIFIED", "supervisor scope")


def edited(content, ext):
    for old, new in {**changes, **headings[ext]}.items():
        check(content.count(old.encode()) == 1, old)
        content = content.replace(old.encode(), new.encode())
    ET.fromstring(content)
    check(b"first 7" not in content.lower() and "41.785–49.285".encode() in content, ext)
    return content


def prepare(ext, write, figures):
    src = source / ("Run_Report." + ext)
    dst = review / ("B21_Gorkha_XY." + ext)
    check(digest(src.read_bytes()) == originals[ext], src)
    buffer = io.BytesIO() if write else None
    expected = {}
    with zipfile.ZipFile(src) as raw:
        check(len(raw.namelist()) == len(set(raw.namelist())), ext)
        for name in raw.namelist():
            data = raw.read(name)
            if name.endswith(".png"):
                check(digest(data) in figures, name)
            elif name != "docProps/thumbnail.jpeg":  # Blank Word template preview in pinned source
                check(name.endswith((".xml", ".rels")) and not private.search(data), name)
            if name == parts[ext]:
                data = edited(data, ext)
            expected[name] = digest(data)
        if write:
            with zipfile.ZipFile(buffer, "w") as package:
                for info in raw.infolist():
                    data = raw.read(info)
                    if info.filename == parts[ext]:
                        data = edited(data, ext)
                    package.writestr(info, data)
    return dst, buffer, expected


def verify(path, expected):
    with zipfile.ZipFile(path) as package:
        check(package.namelist() == list(expected), "package structure")
        for name, sha in expected.items():
            check(digest(package.read(name)) == sha, name)
    print(path.name, path.stat().st_size, digest(path.read_bytes()), len(expected)-1,
          "unchanged parts, 1 corrected text part")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create both files once")
    args = parser.parse_args()
    inspect_run()
    figures = {digest(f.read_bytes()) for f in (source / "figures").glob("*.png")}
    pair = [prepare(ext, args.write, figures) for ext in originals]
    if args.write:
        check(all(not path.exists() for path, _, _ in pair), "Existing publication")
        for path, buffer, _ in pair:
            with path.open("xb") as stream:
                stream.write(buffer.getbuffer())
    for path, _, expected in pair:
        verify(path, expected)


if __name__ == "__main__":
    main()
