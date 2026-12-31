"""[REF docs/source/docs/validation/20261231_REVIEW61/verify_frozen57.py.md]
Offline evidence integrity check only. Does not import project code or run a model.

From the project root, use python -B verify_frozen57.py [ROOT] [--objects GIT_ROOT].
For a Downloads copy, specify the original local Git worktree with --objects.
The published verify57.py remains the semantic check at the frozen revision.
"""

import argparse
import csv
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys

BASE = "74da12890198582877ea06d7d2df9ccd44fde125"
MANIFEST = "docs/validation/20261230_REVIEW57/Evidence.csv"
DIGEST = "f671929da6a8796bc105058c60075af8fd1d117686f120f6071608b7b0b655b7"
TABLES = "docs/validation/20261230_FINAL_SIZES/Tables/"
REPORTS = "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/"
FINALS = REPORTS + "FINAL_SIZES/"
REVIEW = REPORTS + "REVIEW_57/"
# Independently verified successors at 9d82ff626. Never use these as T3 inputs.
SUCCESSORS = {
    "components/ui/damper_review.py": "a55f10b8c158bcad1d9aac4108877b81f1c1c395a2db82365bbabfaf38b44ff6",
    TABLES
    + "Digest.json": "5d11e4034907ce958f88a1aa2eae3d28a175e529beef769d9ec9e09a008262a0",
    TABLES
    + "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    TABLES
    + "Sections.csv": "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    FINALS
    + "Column_Ends.csv": "d936b220011e0fa9ecc7b6cfbe242a7a3d0816dc5f668e5069304ab6626d899b",
    FINALS
    + "Column_Strength.csv": "5ea9738d7f60543ee7531480eb0dfe24d14f135e66f2cd71c6018f926fc6bfca",
    FINALS
    + "Final_Sizes_M0-M6.docx": "da6232a25f12f0e2d2ee1a32cb29b92d9ec0fe04f19382ab8fdb10d4a3c3f977",
    FINALS
    + "Final_Sizes_M0-M6.xlsx": "3577fc59df76fb021321c454bf9c75ff0151d07cff89287771a1c91f246d4331",
    FINALS
    + "Layouts.csv": "75fd6d762c5d75a08237979bf26ae04a967f83803acd485d77075131694624ff",
}
# Further reviewed GUI revisions, SHA-256 after CRLF to LF normalization.
PIN_UI = {
    "components/ui/damper_review.py": "d1aa6cadbb15c8b1e6375963f6b8270250da3678e32a774a6fa3b496c7a97551",
    "components/ui/trial_t3_reports.py": "155e27a69eb9e3f1a93d49a1413d8bbf0633f93d26f6ef0f32f6b66ab505e0b2",
    "components/ui/trial_review.py": "b2a4a7884375a0517fc33d440de02adb766bff732be0b9224d4baa877640ea6a",
}


def digest(data):
    """[REF docs/source/docs/validation/20261231_REVIEW61/verify_frozen57.py.md]"""
    return hashlib.sha256(data).hexdigest()


def local(root, path):
    """[REF docs/source/docs/validation/20261231_REVIEW61/verify_frozen57.py.md]"""
    file = root / path
    if file.resolve() != file or not file.is_file():
        raise ValueError(f"Missing or redirected evidence: {path}")
    data = file.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.startswith("components/") else data


def frozen(objects, path):
    """[REF docs/source/docs/validation/20261231_REVIEW61/verify_frozen57.py.md]"""
    if not (objects / ".git").exists():
        raise ValueError(
            "No local Git history for replaced files. Supply --objects GIT_ROOT "
            "pointing to a local checkout containing " + BASE
        )
    command = [
        "git",
        "--no-pager",
        "--no-replace-objects",
        "--no-lazy-fetch",
        "--no-optional-locks",
        "--git-dir=.git",
        "cat-file",
        "blob",
        BASE + ":" + path,
    ]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    result = subprocess.run(
        command, cwd=objects, env=env, capture_output=True, timeout=30
    )
    if result.returncode:
        raise ValueError(
            f"Cannot read frozen {path} from local Git at {BASE}. "
            "Check local objects and Git support for --no-lazy-fetch."
        )
    return result.stdout


def verify(root, objects=None):
    """[REF docs/source/docs/validation/20261231_REVIEW61/verify_frozen57.py.md]"""
    root = Path(root).resolve()
    data = local(root, MANIFEST)
    if digest(data) != DIGEST:
        raise ValueError("Frozen Review 57 manifest SHA-256 mismatch")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    names = {r["path"] for r in rows}
    if len(names) != 65 or len(rows) != 65:
        raise ValueError("Expected exactly 65 unique manifest entries")
    reports = {p for p in names if p.startswith(REVIEW)}
    if len(reports) != 25 or reports != {
        REVIEW + p.name for p in (root / REVIEW).iterdir()
    }:
        raise ValueError(
            "Review 57 report inventory differs from the 25 frozen entries"
        )
    historical = []
    for row in rows:
        path = row["path"]
        data = local(root, path)
        actual = digest(data)
        if actual == row["sha256"] and len(data) == int(row["bytes"]):
            continue
        if actual not in (SUCCESSORS.get(path), PIN_UI.get(path)):
            raise ValueError(f"Unrecognized replacement: {path} SHA-256 {actual}")
        historical.append(row)
    for row in historical:
        path = row["path"]
        data = frozen(Path(objects).resolve() if objects else root, path)
        if len(data) != int(row["bytes"]) or digest(data) != row["sha256"]:
            raise ValueError(f"Frozen blob failed manifest verification: {path}")
        print("HISTORICAL", BASE, path, row["sha256"])
    print(
        f"Review 57 integrity verified: 65 files including 25 reports, "
        f"{65-len(historical)} local, {len(historical)} historical. No semantic rerun."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--objects", metavar="GIT_ROOT")
    args = parser.parse_args()
    try:
        verify(args.root, args.objects)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Review 57 integrity FAILED: {exc}")
