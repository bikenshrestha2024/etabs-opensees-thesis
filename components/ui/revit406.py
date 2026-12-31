"""Open an isolated CHS406 IFC copy in Revit 2027.
[REF docs/source/components/ui/revit406.py.md]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools/revit406"
TOKEN = "OPENSEES_REVIT406_SESSION"
LAYOUTS = tuple(f"M{i}" for i in range(7))
COLOURS = ("Parts", "Use")
DLL = "ThesisReview.dll"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _expected(layout):
    """Counts refer to physical objects in the progress board, independent of shell subdivisions."""
    steel, devices = ((0, 0), (20, 0), (0, 20), (56, 0), (36, 20), (112, 0), (72, 40))[LAYOUTS.index(layout)]
    return Counter(BEAM=750, COLUMN=450, SLAB=350, PLATE=225, WALL=225,
                   COUPLING=100, BRACE=steel, FVD=devices)


def _checked(path, layout, colour):
    """Check the project's IFC2X3 writer format, including one use card for each unique member."""
    data = path.read_bytes()
    stem = f"{layout}_{colour}"
    if not (data.startswith(b"ISO-10303-21;") and data.rstrip().endswith(b"END-ISO-10303-21;")
            and f"FILE_NAME('{stem}.ifc',".encode() in data and b"FILE_SCHEMA(('IFC2X3'));" in data
            and re.search(rb"=IFCPROJECT\('[^']+',#\d+,'" + f"{layout} {colour}".encode() + rb"',", data)):
        raise ValueError(f"Missing or inconsistent IFC header or footer for {stem}")
    # Old progress_board.rooted already supplied Description. Remove only a repeated
    # null field on the two known records in memory. Preserve coordinates and GUIDs.
    data = re.sub(rb"(?m)^(#\d+=IFC(?:PROPERTYSET|RELDEFINESBYPROPERTIES)\('[^']+',#\d+,'Thesis check',\$),\$,",
                  rb"\1,", data)
    members = re.findall(
        rb"(?m)^#(\d+)=IFC(?:BEAM|COLUMN|SLAB|PLATE|WALL|MEMBER|BUILDINGELEMENTPROXY)"
        rb"\('([^']+)',#\d+,'[^']+',\$,'([^']+)',", data,
    )
    ids = {i for i, _, _ in members}
    guids = {gid for _, gid, _ in members}
    actual = Counter(name.decode("ascii") for _, _, name in members)
    if (actual != _expected(layout) or len(ids) != len(members) or len(guids) != len(members)
            or data.count(b"=IFCBUILDINGSTOREY(") != 25
            or data.count(b" CHS 406.4x20 mm'") != actual["BRACE"]
            or data.count(b" Steel 28 mm'") != actual["PLATE"]):
        raise ValueError(f"Incorrect {stem} assignments or sizes. Refresh the CHS406.4 x 20 export.")
    cards = re.findall(rb"(?m)^#(\d+)=IFCPROPERTYSET\('[^']+',#\d+,'Thesis check',\$,\(#[\d,#]+\)\);", data)
    links = re.findall(rb"=IFCRELDEFINESBYPROPERTIES\('[^']+',#\d+,'Thesis check',\$,\(#(\d+)\),#(\d+)\);", data)
    if (len(links) != len(cards) or len(links) != len(members) or len(set(cards)) != len(cards)
            or {i for i, _ in links} != ids or {c for _, c in links} != set(cards)):
        raise ValueError(f"Incomplete or duplicate property links for {stem}")
    return data


def _executable():
    candidates = (
        Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Autodesk/Revit 2027",
        Path("D:/Autodesk 2027/Revit/Revit 2027"),
    )
    for folder in candidates:
        if all((folder / f).is_file() for f in ("Revit.exe", "RevitAPI.dll", "RevitAPIUI.dll")):
            return folder / "Revit.exe"
    raise FileNotFoundError("Revit 2027 and its API assemblies are required for this command.")


def check_link(path):
    """Compare Revit 2027's English Link IFC import log with the selected model.

    [REF docs/source/components/ui/revit406.py.md]
    """
    path = Path(path)
    if not re.fullmatch(r"M[0-6]_(Parts|Use)\.ifc", path.name):
        raise ValueError("Choose a CHS406 layout IFC.")
    layout, colour = path.stem.split("_")
    data = _checked(path, layout, colour)
    if data != path.read_bytes():
        raise ValueError("Link the corrected session IFC before checking the import.")
    rvt = path.with_suffix(".ifc.RVT")
    log = path.with_suffix(".ifc.log.html")
    for file in (rvt, log):
        if not file.is_file() or not file.stat().st_size or file.stat().st_mtime < path.stat().st_mtime:
            raise ValueError(f"Missing, incomplete or older than the IFC: {file}")
    rows = re.findall(r"<tr><td>([^<]+)<td>(\d+)", log.read_text(encoding="utf-8-sig"))
    counts = {tag: int(number) for tag, number in rows}
    expected = _expected(layout)
    beams = expected["BEAM"] + expected["COUPLING"]
    check = {
        "IfcBuildingStorey": 25, "IfcBeam": beams, "IfcMember": expected["BRACE"],
        "IfcPlate": expected["PLATE"], "IfcBuildingElementProxy": expected["FVD"],
        "IfcWall": expected["WALL"], "IfcSlab": expected["SLAB"], "IfcColumn": expected["COLUMN"],
        "(Columns) DirectShape": expected["COLUMN"], "(Walls) DirectShape": expected["WALL"],
        "(Floors) DirectShape": expected["SLAB"], "(Generic Models) DirectShape": expected["FVD"],
        "(Structural Framing) DirectShape": beams + expected["PLATE"] + expected["BRACE"],
    }
    for key, value in check.items():
        if counts.get(key, 0) != value:
            raise ValueError(f"{key}: expected {value}, found {counts.get(key, 0)}. Check {log}")
    total = sum(value for key, value in counts.items() if key.endswith(" DirectShape"))
    if total != sum(expected.values()):
        raise ValueError("Unexpected Revit DirectShape count.")
    return {"ifc": str(path), "rvt": str(rvt), "log": str(log), "objects": total,
            "source_counts": dict(expected), "revit_counts": counts, "sha256": hashlib.sha256(data).hexdigest()}


def _addins():
    return Path(os.environ["APPDATA"]) / "Autodesk/Revit/Addins/2027"


def _sessions():
    return Path(os.environ["LOCALAPPDATA"]) / "OpenSeesThesis/Revit2027"


def _build(session):
    project = session / "source"
    project.mkdir()
    for name in ("ThesisReview.csproj", "ThesisReview.cs"):
        shutil.copyfile(SOURCE / name, project / name)
    dotnet = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "dotnet/dotnet.exe"
    command = [str(dotnet), "build", "ThesisReview.csproj", "-c", "Release", "-o", str(session),
               "-p:RevitFolder=" + str(_executable().parent),
               "-p:RestoreSources=" + str(project), "-p:NuGetAudit=false",
               "-p:UseSharedCompilation=false", "--nologo"]
    with (session / "build.log").open("xb") as log:
        try:
            build_env = dict(os.environ, DOTNET_CLI_HOME=str(project), DOTNET_CLI_TELEMETRY_OPTOUT="1",
                             DOTNET_GENERATE_ASPNET_CERTIFICATE="0", DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="0")
            process = subprocess.run(command, cwd=project, env=build_env, stdout=log, stderr=subprocess.STDOUT,
                                     creationflags=HIDDEN, timeout=90)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Revit build exceeded 90 seconds. See {log.name}") from exc
    if process.returncode or not (session / DLL).is_file():
        raise RuntimeError(f"Building the Revit 2027 bridge requires the .NET 10 SDK. See {log.name}")
    _verify_entrypoint(session / DLL)


def _verify_entrypoint(dll):
    # A .NET SDK build can succeed with only auto-generated assembly metadata.
    # Reject an empty bridge before starting Revit or registering a manifest.
    strings = dll.read_bytes()
    if any(symbol + b"\x00" not in strings for symbol in (
            b"ImportReview", b"IExternalApplication", b"OnStartup", b"OnShutdown", b"OpenIFCDocument")):
        raise RuntimeError(f"Revit entry point missing in {dll}. Check the Compile items in ThesisReview.csproj.")


def _launch(session):
    """Run in a separate helper process. Clean up only our exact temporary manifest."""
    addins = _addins()
    addins.mkdir(parents=True, exist_ok=True)
    uid = str(uuid.uuid4())
    manifest = addins / f"OpenSeesThesis-{uid}.addin"
    root = ET.Element("RevitAddIns")
    app = ET.SubElement(root, "AddIn", Type="Application")
    for key, value in (("Name", "OpenSees Thesis - IFC Review"), ("Assembly", str(session / DLL)),
                       ("AddInId", uid), ("FullClassName", "ThesisReview.ImportReview"),
                       ("VendorId", "THES"), ("VendorDescription", "Local OpenSees thesis review")):
        ET.SubElement(app, key).text = value
    settings = ET.SubElement(root, "ManifestSettings")
    ET.SubElement(settings, "UseRevitContext").text = "False"
    encoded = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with manifest.open("xb") as f:
        f.write(encoded)
    try:
        revit = subprocess.Popen([str(_executable())], cwd=_executable().parent,
                                 env={**os.environ, TOKEN: str(session)})
        deadline = time.monotonic() + 300
        while not (session / "started.txt").exists():
            if (session / "startup_error.txt").is_file():
                raise RuntimeError("Revit startup failed. See startup_error.txt.")
            if revit.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("Revit did not acknowledge the temporary add-in. Review the Revit startup dialogs.")
            time.sleep(.5)
    finally:
        if manifest.is_file() and manifest.read_bytes() == encoded:
            manifest.unlink()


def _has_headroom():
    """Reserve space for the Revit process and temporary IFC conversion during solver runs."""
    try:
        from psutil import virtual_memory
        return virtual_memory().available >= 4 * 1024**3
    except (ImportError, OSError):
        return False


def _link_ifc(session, name, reason):
    """Offer Revit's built-in workflow without installing an add-in or modifying an open project."""
    message = (f"In a new metric Revit project choose Insert > Link IFC > {name}. "
               "Select Auto - IFC Origin to Internal Origin. Open the default 3D view and choose Shaded.")
    (session / "Link IFC.txt").write_text(
        f"{reason}\n\n{message}\n\nFile\n{session / name}\n"
        "Save the project beside the IFC and its generated .ifc.RVT. Use one layout and colour per project.\n",
        encoding="utf-8")
    (session / "status.json").write_text(
        json.dumps({"state": "LINK_IFC_REQUIRED", "ifc": name, "reason": reason}), encoding="utf-8")
    try:
        os.startfile(session)
    except OSError:
        pass  # The caller also receives the absolute path.
    return f"{message}\n{session}\n{reason}"


def _submit(session, name):
    try:
        if not _has_headroom():
            raise RuntimeError("Could not confirm 4 GiB free memory for another desktop session.")
        _build(session)
        with (session / "launcher.log").open("xb") as log:
            subprocess.Popen([sys.executable, "-m", "components.ui.revit406", "--launch", session.name],
                             cwd=ROOT, creationflags=HIDDEN, stdout=log, stderr=subprocess.STDOUT)
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(_link_ifc(session, name, str(exc))) from exc


def _current_data(case):
    """Verify the same saved model, assignment counts and section names as the Studio."""
    from components.model.common_sections import CASES, CURRENT_STUDY, beam_schedule, case_differences, plate_schedule
    from components.ui.common_revit import page

    layout = case.root.name
    if layout not in LAYOUTS or not case.root.parent.match(CASES[CURRENT_STUDY]) or case_differences(case.root):
        raise ValueError("Refresh the current M0–M6 assembly before opening Revit.")
    index = page(case)
    if not index:
        raise ValueError("Refresh matching files with python -m components.ui.common_revit STUDY_FOLDER")
    path = index.parent / f"Common_{layout}.ifc"
    data = path.read_bytes()
    members = re.findall(
        rb"(?m)^#\d+=IFC(?:BEAM|COLUMN|SLAB|PLATE|WALL|MEMBER|BUILDINGELEMENTPROXY)"
        rb"\('([^']+)',#\d+,'([^']+)',\$,'([^']+)',", data)
    actual = Counter(kind.decode("ascii") for _, _, kind in members)
    beams = Counter({f" Beam {w}*{d}'": sum(beam_schedule(k).get((w, d), 0) for k in range(1, 26)) for k in range(1, 26) for w, d in beam_schedule(k)})
    plates = Counter(f" Steel {1000 * t:g} mm'" for t in plate_schedule() for _ in range(9))          # nine wall piers in every storey
    if (actual != _expected(layout) or len({guid for guid, _, _ in members}) != len(members)
            or data.count(b"=IFCBUILDINGSTOREY(") != 25
            or any(data.count(name.encode()) != n for name, n in (beams | plates).items())
            or data.count(b" CHS 406.4x20 mm'") != actual["BRACE"]):
        raise ValueError(f"Revit member or section mismatch in {layout}.")
    return path, data


def open_current(case):
    """Submit one verified current project to Revit 2027 without altering older exports.

    [REF docs/source/components/ui/revit406.py.md]
    """
    path, data = _current_data(case)
    return _stage(path, data, case.root.name, "Parts", "P36")


def open_revit(study, layout, colour="Parts", *, net_folder=None):
    """Launch the selected IFC in a new Revit 2027 process and return its isolated session folder.

    A returned Path identifies a submitted request. Inspect status.json for the Revit-side outcome.
    [REF docs/source/components/ui/revit406.py.md]
    """
    if layout not in LAYOUTS or colour not in COLOURS:
        raise ValueError("Choose M0 to M6 and Parts or Use.")
    if os.name != "nt":
        raise RuntimeError("This command needs the Revit 2027 Windows desktop application.")
    source = Path(net_folder) if net_folder is not None else Path(study) / "PROGRESS_3D/Revit"
    name = f"{layout}_{colour}.ifc"
    data = _checked(source / name, layout, colour)
    return _stage(source / name, data, layout, colour, "Net20" if net_folder is not None else "Archive")


def _stage(source_path, data, layout, colour, basis):
    name = f"{layout}_{colour}.ifc"
    _executable()
    base = _sessions()
    base.mkdir(parents=True, exist_ok=True)
    session = Path(tempfile.mkdtemp(prefix=f"{basis}_{name[:-4]}_", dir=base))
    (session / name).write_bytes(data)
    (session / "request.json").write_text(json.dumps({
        "ifc": name, "basis": basis, "sha256": hashlib.sha256(data).hexdigest(),
        "source": str(source_path.absolute()), "expected": sum(_expected(layout).values()),
    }, indent=2), encoding="utf-8")
    _submit(session, name)
    return session


def _main():
    if len(sys.argv) == 3 and sys.argv[1] == "--check-link":
        print(json.dumps(check_link(sys.argv[2]), indent=2))
        return
    if sys.argv[1:2] == ["--launch"]:
        if len(sys.argv) != 3 or not re.fullmatch(r"(Archive|Net20|P36)_M[0-6]_(Parts|Use)_[a-z0-9_]+", sys.argv[2]):
            raise ValueError("Invalid review session name")
        session = _sessions() / sys.argv[2]
        _, layout, colour, _ = session.name.split("_", 3)
        if not session.resolve().is_relative_to(_sessions().resolve()) or not (session / DLL).is_file():
            raise ValueError("Invalid review session")
        try:
            if not _has_headroom():
                raise RuntimeError("No longer enough free memory for another Revit session.")
            _launch(session)
        except (OSError, RuntimeError) as exc:
            (session / "launcher_error.txt").write_text(str(exc), encoding="utf-8")
            _link_ifc(session, f"{layout}_{colour}.ifc", str(exc))
            raise
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("layout", choices=LAYOUTS)
    parser.add_argument("colour", choices=COLOURS, default="Parts", nargs="?")
    parser.add_argument("--net-folder", type=Path)
    args = parser.parse_args()
    from components.model.common_sections import CASES, CURRENT_STUDY
    if args.study.resolve().match(CASES[CURRENT_STUDY]):
        if args.net_folder or args.colour != "Parts":
            parser.error("Use the current model's Parts view without an archive override.")
        from components.ui.opensees_studio_case import load_case
        print(open_current(load_case(args.study.resolve() / args.layout)))
    else:
        print(open_revit(args.study, args.layout, args.colour, net_folder=args.net_folder))


if __name__ == "__main__":
    _main()
