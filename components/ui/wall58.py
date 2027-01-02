"""Checked strength envelopes from closed member histories. [REF docs/source/components/ui/wall58.py.md]"""
import gzip
import hashlib
import json
from pathlib import Path

STORE = Path(__file__).resolve().parents[2]/"docs/validation/20270102_FORM46"
DIGEST = "ec95fd4800de5f53ecc5c77fd5293b93fd098533165628db9f9e1b651dccd125"


def envelopes(data):
    """Read only matched, corrected N–M envelopes. [REF docs/source/components/ui/wall58.py.md]"""
    from components.ui.section58 import verified
    rows = verified(data)
    raw = (STORE/"Wall58.json.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Wall envelope archive changed")
    result = {}
    for x in json.loads(gzip.decompress(raw)):
        run = x["Run"]
        if run not in rows:
            continue
        old = rows[run]["wall_section"]
        if run in result or min(abs(old["use"]-x[k]) for k in ("Original D/C","Expected D/C")) > .0000051:
            raise ValueError("Mismatched whole-wall comparison for " + run)
        result[run] = x
    return result
