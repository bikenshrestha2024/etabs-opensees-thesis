"""Checked strength envelopes from closed member histories. [REF docs/source/components/ui/wall58.py.md]"""
import gzip
import hashlib
import json
from pathlib import Path

STORE = Path(__file__).resolve().parents[2]/"docs/validation/20270102_FORM46"
DIGEST = "ec95fd4800de5f53ecc5c77fd5293b93fd098533165628db9f9e1b651dccd125"


def archive():
    """The fixed replay after its digest was checked. [REF docs/source/components/ui/wall58.py.md]"""
    raw = (STORE/"Wall58.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Wall envelope archive changed")
    return json.loads(gzip.decompress(raw))


def published(run, row, fields):
    """The same envelope from the shared table ``Sections.csv``, for a run that the fixed replay does not hold yet.

    Both use ``section58.wall_curve``. The 310.5 MPa case and the counts come from the replay only and stay empty here.
    [REF docs/source/components/ui/wall58.py.md]
    """
    source = {"Run": run, "Model Fy D/C": float(row["use_345"]), "Expected D/C": row["use"]}
    for basis, end in (("Model", "_345"), ("Expected", "")):
        source |= {f"{basis} pier": row["place" + end], f"{basis} time (s)": float(row["time_345_s" if end else "time_s"]),
                   **{f"{basis} {name}": float(row[f"{key}{end}_{unit}"]) for name, key, unit in
                      (("N (kN)", "N", "kN"), ("V (kN)", "V", "kN"), ("M (kNm)", "M", "kNm"))}}
    return {k: source.get(k) for k in fields}


def envelopes(data):
    """Corrected N–M envelopes, from the fixed replay or else from the shared table. [REF docs/source/components/ui/wall58.py.md]"""
    from components.ui.section58 import verified
    rows, result, records = verified(data), {}, archive()
    for x in records:
        run = x["Run"]
        if run not in rows:
            continue
        old = rows[run]["wall_section"]
        if run in result or min(abs(old["use"]-x[k]) for k in ("Original D/C","Expected D/C")) > .0000051:
            raise ValueError("Mismatched whole-wall comparison for " + run)
        result[run] = x
    for run, pair in rows.items():
        if run not in result and pair["wall_section"].get("use_345"):
            result[run] = published(run, pair["wall_section"], records[0])
    return result
