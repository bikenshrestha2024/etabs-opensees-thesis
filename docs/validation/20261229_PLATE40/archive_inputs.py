"""Copy completed isolated CQC inputs into the portable Studio archive. No solver or Git commands."""
import csv
import io
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from components.ui import plate_batch as batch


def put(path, content):
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("Archive differs at " + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(content)


def collect():
    root = batch.locate()
    if root is None:
        raise FileNotFoundError("Run from the analysis PC with the matched M5 models")
    dest = batch.CODE / batch.INPUT_FOLDER
    text = (root / "Studio/Headers.log").read_text("utf-8")
    entries = [json.loads(line) for line in text.splitlines() if line.startswith("{") and line.endswith("}")]
    for key in batch.MODELS:
        rows = batch.coupling_rows(root, key)
        if not rows:
            print(key, "pending")
            continue
        mid, cid = batch.IDENTITIES[key]
        folder = batch.paths(root, key)[2].parent / "Header"
        src = folder / f"Verified_ULS_TBI_{mid[:12]}_{cid[:12]}.json"
        info, = [r for r in entries if r["study"] == key and r["receipt_sha256"] == batch.digest(src)]
        content = src.read_bytes()
        if ((info["model_sha256"], info["config_sha256"]) != (mid, cid)
                or rows[0]["vu_kN"] != info["peak_kN"]
                or sorted(json.loads(content)["lintels"], key=lambda r: -r["vu_kN"]) != rows
                or re.search(rb"[A-Za-z]:[/\\]|/Users/", content)):
            raise ValueError(key + " incomplete or non-portable result")
        table = io.StringIO()
        writer = csv.DictWriter(table, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        put(dest / (key + "-receipt.json"), (json.dumps(info, indent=2, sort_keys=True)+"\n").encode())
        put(dest / (key + ".json"), content)
        csv_file = dest / (key + ".csv")
        if csv_file.is_file():
            with csv_file.open(encoding="utf-8-sig", newline="") as source:
                if list(csv.DictReader(source)) != list(csv.DictReader(io.StringIO(table.getvalue()))):
                    raise ValueError(key + " tabulated results differ")
        else:
            put(csv_file, table.getvalue().encode())
        if batch.coupling_rows(None, key) != rows:
            raise ValueError(key + " offline receipt mismatch")
        print(key, len(rows), rows[0]["object"], rows[0]["vu_kN"], "kN")


if __name__ == "__main__":
    collect()
