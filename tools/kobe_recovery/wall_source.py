"""Apply the trial-state consistency repair to one reviewed upstream checkout.

[REF wall_source.py.md] This file never edits an installed solver.
"""

import argparse
import hashlib
import subprocess
from pathlib import Path

REVISION = "04ed155cffe8fa22735cbef1347c7566e05594c3"
FILE = "SRC/material/nD/PlasticDamageConcretePlaneStress.cpp"
BLOB = "45e6052077e4e5826f8c000af5868e7140b8e579"


def corrected(source):
    """Keep the damage drivers and their derivatives on the stress branch actually used."""
    lines = source.splitlines(keepends=True)
    if (
        len(lines) < 830
        or lines[405].strip() != "lam = 0.0;"
        or lines[806].strip() != "if (LDeps > 0.0) {"
        or "taun = taunt * lam;" not in lines[381]
        or "taup = taupt * lam;" not in lines[382]
    ):
        raise ValueError("Unexpected constitutive branches")
    # The native zero multiplier is a sentinel for unscaled effective stress.
    # In this case the tangent must avoid dividing by the sentinel.
    lines[806] = "     if (lam > 0.0) {\n"
    lines[405] += (
        "         // No plastic increment. Use the same trial effective stress for damage.\n"
        "         taun = taunt;\n"
        "         taup = taupt;\n"
    )
    return "".join(lines)


def apply(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    path = root / FILE
    if (
        git("rev-parse", "HEAD") != REVISION
        or git("hash-object", "--path", FILE, FILE) != BLOB
        or path.resolve() != root.resolve() / FILE
    ):
        raise ValueError(
            "Use an unmodified upstream material in the pinned source checkout"
        )
    data = corrected(path.read_text(encoding="utf8")).encode("utf8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout", type=Path)
    print("Patched material SHA256", apply(p.parse_args().checkout))
