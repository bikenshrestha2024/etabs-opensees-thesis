"""Independent check after device substitution on the same elastic reference."""

import sys
from modal import COUNTS, directory, derive

if __name__ == "__main__":
    import psutil

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    k = sys.argv[1]
    n = int(sys.argv[2])
    assert COUNTS[k] > 0
    dest = directory(k) / f"DeviceMass_{n}"
    dest.mkdir(exist_ok=False, parents=True)
    derive(dest, k, n, audit_only=True)
