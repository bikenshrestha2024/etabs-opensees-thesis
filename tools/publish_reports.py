"""Copy the REPORTS folder of a study into the repository, without private paths.

    python tools/publish_reports.py "<study>/REPORTS" REPORTS
    python tools/publish_reports.py "<other study>/REPORTS" REPORTS --study Common_sizes

Left out: short trials, single figures and data cards (the Word file and the result book hold them), model checks, tables with nodes of the model,
and every file that still names a folder of this computer or an e-mail address. The names of the files left out are printed.

[REF docs/source/tools/publish_reports.py.md]
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import re
import shutil
import sys
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from components.validation import report_folder as folder     # noqa: E402

LIMIT = 20_000_000
NOTE = ("This is the public copy. Short trials, single figures, model checks, tables with nodes of the model, raw histories and files that name private "
        "folders stay on the computer that ran them.\n\n"
        "**Wall area correction, 24 December 2026.** Equivalent static, response spectrum, steel design and sizing results saved from 22 to 24 December "
        "2026 used an Aw for the X walls that is 5.5 % too low (6 m bays in place of two connected 12 m walls). Their X base shear at ULS is too low. "
        "Wait for the rerun before using them. The study `STUDIES/Common_sizes` was rerun with the correct area on 24 December 2026. "
        "See [wall grouping](../docs/nbc105/WALL_GROUPING_AW_METHOD.md) and the "
        "[period and mesh check](../REVIEW_MAIN/02_ESM/20261224_RAYLEIGH_LUMPED_MASS_AND_MESH_DIRECT_CHECK.md).")
NODES = {"node", "node_i", "node_j", "solver_tag"}
TEXT = (".csv", ".html", ".md")
PACKED = (".xlsx", ".docx")
PRIVATE = re.compile(rb"[A-Za-z]:(?:\\|/)+(?:Users|Documents)|(?<![A-Za-z]:)(?:\\|/)Users(?:\\|/)|/home/[a-z]|(?<![A-Za-z])[A-Z]:\\+[A-Z][\w -]+\\|[\w.+-]+@[\w-]+\.(?:com|org|net|edu|np)\b")


def _wanted(path, file):
    """Why a file stays local, or an empty text."""
    if path.suffix.lower() not in (*TEXT, *PACKED, ".pdf") or f"/{folder.TRIALS}/" in file:
        return "trial, figure or data card"
    if "/9_MODEL_CHECKS/" in file or path.name.startswith("MRSM_Results"):
        return "holds nodes and elements of the model"
    if not path.is_file():
        return "no longer in the folder"
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            if NODES & {name.strip().strip('"') for name in stream.readline().split(",")}:
                return "holds nodes of the model"
    return ""


def shorten(data, base):
    """Remove the folder of the study from every written form of its path. A folder beside the study becomes ``../``.

    [REF docs/source/tools/publish_reports.py.md]
    """
    for place, new in ((base, b""), (base.parent, b"../")):
        for form in (place.as_uri(), str(place).replace("\\", "\\\\"), str(place), place.as_posix()):
            data = re.sub(re.escape(form.encode()) + rb"(?:\\\\|\\|/)", new, data, flags=re.IGNORECASE)
            data = re.sub(re.escape(form.encode()) + rb"(?![\w -])", new or b".", data, flags=re.IGNORECASE)
    return data


def _streams(data):
    for part in re.findall(rb"stream\r?\n(.*?)endstream", data, flags=re.DOTALL):
        try:
            yield zlib.decompress(part)
        except zlib.error:
            continue


def clean(path, base):
    """Bytes of the public copy and what is still private in it. [REF docs/source/tools/publish_reports.py.md]"""
    data, kind = path.read_bytes(), path.suffix.lower()
    if kind in TEXT:
        data = shorten(data, base)
        return data, PRIVATE.search(data)
    if kind == ".pdf":
        head = re.sub(rb"stream\r?\n.*?endstream", b"", data, flags=re.DOTALL)
        return data, next((hit for part in (head, *_streams(data)) if (hit := PRIVATE.search(part))), None)
    if not zipfile.is_zipfile(path):
        return data, PRIVATE.search(data)
    with zipfile.ZipFile(path) as old:
        parts = [(entry, old.read(entry)) for entry in old.infolist()]
    short = [shorten(part, base) if entry.filename.endswith((".xml", ".rels")) else part for entry, part in parts]
    hit = next((h for (entry, _), part in zip(parts, short) if entry.filename.endswith((".xml", ".rels")) and (h := PRIVATE.search(part))), None)
    if all(new is old or new == old for new, (_, old) in zip(short, parts)):
        return data, hit
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for (entry, _), part in zip(parts, short):
            new.writestr(entry, part, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue(), hit


def publish(source, target, without=(), study=""):
    """Write the public copy and its index. Files of an earlier copy that are no longer wanted go. ``without`` names folders to leave out.

    ``study`` puts the files into STUDIES/<name>. The reports of every other study stay as they are. [REF docs/source/tools/publish_reports.py.md]
    """
    if study and not re.fullmatch(r"[A-Za-z0-9_-]+", study):
        raise ValueError(f"The name of a study holds letters, digits, _ and - only: {study!r}")
    source, target = Path(source).resolve(), Path(target).resolve()
    place = f"{folder.STUDIES}/{study}/" if study else ""

    def mine(file, row):
        if study:
            return file.startswith(place)
        return not file.startswith(f"{folder.STUDIES}/") and (not row["source"] or (source.parent / Path(row["source"]).parts[0]).exists())

    earlier, rows, left = folder.index_rows(target), folder.index_rows(source), []
    keep = {}
    for file, row in rows.items():
        path = source / file
        reason = "left out as asked" if set(without) & set(Path(file).parts) else _wanted(path, file)
        if not reason:
            data, hit = clean(path, source.parent)
            reason = f"private text {hit.group().decode(errors='replace')!r}" if hit else "larger than 20 MB" if len(data) > LIMIT else ""
        if reason:
            left.append(f"{file}: {reason}")
            continue
        new = target / (place + file)
        new.parent.mkdir(parents=True, exist_ok=True)
        if not new.is_file() or new.read_bytes() != data:
            new.write_bytes(data)
            shutil.copystat(path, new)
        keep[place + file] = {**row, "file": place + file}
    others = {file: row for file, row in earlier.items() if file not in keep and not mine(file, row)}
    for file in set(earlier) - set(keep) - set(others):
        (target / file).unlink(missing_ok=True)
    rows = [{**row, "state": "public copy", "sha256": folder._hash(target / file), "size_kB": f"{(target / file).stat().st_size / 1000:.1f}"}
            for file, row in keep.items()]
    folder.save_index(target, [*others.values(), *rows] if study else [*rows, *others.values()], NOTE)
    return dict(folder=target, files=len(keep), left_out=left)


def main(argv=None):
    """[REF docs/source/tools/publish_reports.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--without", action="append", default=[], metavar="FOLDER", help="Name of a folder to leave out, for example an older comparison")
    parser.add_argument("--study", default="", metavar="NAME", help="Publish a second study into STUDIES/NAME and leave all other reports as they are")
    args = parser.parse_args(argv)
    done = publish(args.source, args.target, args.without, args.study)
    for line in done["left_out"]:
        if "trial, figure" not in line:
            print(f"[LEFT OUT] {line}")
    print(f"[OUTPUT] {done['files']} files in {done['folder']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
