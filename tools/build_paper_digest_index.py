"""Build the machine-readable index of the plain-text paper digests in LITERATURE/PAPER_DIGESTS.

[REF docs/source/tools/build_paper_digest_index.py.md]
[REF LITERATURE/MASTER_LITERATURE_INDEX.csv]
Each ``L###_digest.md`` starts with ``Key: value`` lines.  This tool checks the ID and DOI against the master index and
writes INDEX.csv and INDEX.json next to the digests.  No network, no PDF is opened.  A digest is a reading aid with its read
basis stated; it is not evidence about any model value.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["ID", "Title", "Authors", "Journal", "Year", "Topic", "Thesis_relevance", "Read_status",
            "Read_basis", "Pages", "SHA256", "Licence_note", "Code_use"]


def parse(path: Path) -> dict:
    head = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            break
        key, _, val = line.partition(": ")
        head[key.strip()] = val.strip()
    return head


def build(root: Path = ROOT) -> list[dict]:
    with (root / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").open(encoding="utf-8", newline="") as fh:
        master = {r["ID"]: r for r in csv.DictReader(fh)}
    rows = []
    for p in sorted((root / "LITERATURE" / "PAPER_DIGESTS").glob("L*_digest.md")):
        h = parse(p)
        missing = [k for k in REQUIRED if not h.get(k)]
        if missing:
            raise ValueError(f"{p.name}: missing {missing}")
        m = master.get(h["ID"])
        if m is None:
            raise ValueError(f"{p.name}: ID not in master index")
        if m["DOI"].lower() != h["DOI"].lower():
            raise ValueError(f"{p.name}: DOI differs from master index")
        h["File"] = p.name
        h.setdefault("DOI", "")
        rows.append({k: h[k] for k in ["ID", "DOI"] + REQUIRED[1:] + ["File"]})
    return rows


def write(rows, out: Path):
    with (out / "INDEX.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    (out / "INDEX.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    rows = build(a.root)
    write(rows, a.root / "LITERATURE" / "PAPER_DIGESTS")
    print(f"{len(rows)} digests indexed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
