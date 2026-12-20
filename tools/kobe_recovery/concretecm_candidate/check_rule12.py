"""Run this isolated synthetic regression in a disposable process. See check_rule12.py.md."""

import argparse
import hashlib
import importlib
import json
import math
import sys
from pathlib import Path

# The two source fingerprints ignore CRLF versus LF only.
SOURCE = {
    "original": "ed555836ed90aa49af5d8fc9c0089bfd280e24e530c741a85df0ba594d3dcabe",
    "candidate": "928ac09f9c2a68119a795d2e93a62305057caeb58c13d5ff691905209869ac4d",
}
CARD = (-50_000.0, -0.005, 30_000_000.0, 1.5, 1.022, 2_500.0, 0.00008, 1.2, 10_000.0)
MICROSTRAIN = (100, 80, 90, 85, 88, 89)
# Standalone C++ candidate. The two Rule 12 values also lie on the
# line between the 85 and 90 microstrain responses on this path.
EXPECTED = (
    (2428.663664264914, -6037008.767354),
    (1828.665161127346, 29999396.367634),
    (2089.243869099792, 26057870.797245),
    (1958.954515113569, 26057870.797245),
    (2037.128127505303, 26057870.797245),
    (2063.185998302548, 26057870.797245),
)


def replay(api):
    """Commit once per strain. Wipe the isolated process domain on entry and exit."""
    rows = []
    api.wipe()
    try:
        api.uniaxialMaterial("ConcreteCM", 1, *CARD)
        api.testUniaxialMaterial(1)
        for strain, expected in zip(MICROSTRAIN, EXPECTED, strict=True):
            api.setStrain(strain * 1e-6)
            actual = (api.getStress(), api.getTangent())
            rows.append(
                {
                    "microstrain": strain,
                    "stress_tangent_kPa": [
                        x if math.isfinite(x) else str(x) for x in actual
                    ],
                    "matches": all(
                        math.isclose(x, y, rel_tol=1e-8, abs_tol=1e-7)
                        for x, y in zip(actual, expected, strict=True)
                    ),
                }
            )
    finally:
        api.wipe()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--original", type=Path, metavar="ConcreteCM.cpp")
    options.add_argument("--candidate", type=Path, metavar="ConcreteCM.cpp")
    options.add_argument("--module", choices=("openseespy.opensees", "opensees"))
    args = parser.parse_args()
    if args.original or args.candidate:
        kind = "original" if args.original else "candidate"
        data = (args.original or args.candidate).read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(data).hexdigest()
        ok = digest == SOURCE[kind]
        print(json.dumps({"source": kind, "sha256_lf": digest, "matches": ok}))
        return 0 if ok else 1

    ops = importlib.import_module(args.module or "openseespy.opensees")
    module = sys.modules[ops.version.__module__]
    with Path(module.__file__).open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    rows = replay(ops)
    ok = all(row["matches"] for row in rows)
    print(
        json.dumps(
            {
                "version": ops.version(),
                "module": module.__name__,
                "module_sha256": digest,
                "card_kPa": CARD,
                "rows": rows,
                "matches_candidate": ok,
            },
            allow_nan=False,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
