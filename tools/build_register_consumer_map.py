"""Record which verified-register keys production modules actually read at run time.

Runs the test suite in-process with `verified_source_values.get/value` wrapped; a read counts only when the calling
frame is a production module (not tests, tools or the register itself). Output: LITERATURE/Components/REGISTER_RUNTIME_CONSUMERS.json.
[REF L-register Verified source value register]
"""
import collections
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "LITERATURE" / "Components" / "REGISTER_RUNTIME_CONSUMERS.json"


def main() -> int:
    import pytest
    from components.sections import verified_source_values as vsv
    seen = collections.defaultdict(set)
    orig_get = vsv.get

    def _record(key):
        for fr in inspect.stack()[2:8]:
            f = Path(fr.filename).resolve()
            try:
                rel = f.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            if rel.startswith(("tests/", "tools/")) or rel.endswith("verified_source_values.py"):
                continue
            seen[key].add(rel)
            break

    def get(key, *a, **k):
        _record(key)
        return orig_get(key, *a, **k)

    vsv.get = get
    rc = pytest.main(["tests", "-q", "-p", "no:cacheprovider", "--deselect", "tests/test_material_result_display_recovery.py"])
    vsv.get = orig_get
    OUT.write_text(json.dumps({k: sorted(v) for k, v in sorted(seen.items())}, indent=1), encoding="utf-8")
    print(f"keys read by production modules: {len(seen)} of {len(vsv.keys())}; pytest rc={rc}")
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
