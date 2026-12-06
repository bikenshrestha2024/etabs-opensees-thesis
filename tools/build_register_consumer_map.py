"""Record which verified-register keys production modules read during tests.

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


def _production_consumer(frame, root):
    """Return the first eligible caller among at most six frames.

    Args:
        frame: First candidate caller frame, after skipping the wrappers.
        root: Resolved repository root.

    Returns:
        Repository-relative source path or None if no candidate qualifies.

    References:
        [REF docs/source/tools/build_register_consumer_map.py.md]

    Limitations:
        Ignore synthetic frame names before resolving repository paths.
        Attribution is observed during tests, not a proof
        that all production execution paths consume these values.
    """
    for _ in range(6):
        if frame is None:
            break
        filename = inspect.getsourcefile(frame) or inspect.getfile(frame)
        function = frame.f_code.co_name
        frame = frame.f_back
        if filename.startswith('<'):
            continue
        try:
            rel = Path(filename).resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel.startswith(("tests/", "tools/")) or rel.endswith(("verified_source_values.py", "conftest.py")):
            continue
        # A generic lookup can expose every key without a production consumer.
        if rel == "components/sections/literature_parameter_sets.py" and function in ("family", "<dictcomp>"):
            continue
        return rel
    return None


def main() -> int:
    """Run the existing consumer audit and restore the instrumented accessor.

    References:
        [REF docs/source/tools/build_register_consumer_map.py.md]
    """
    import pytest
    from components.sections import verified_source_values as vsv
    seen = collections.defaultdict(set)
    orig_get = vsv.get

    def _record(key):
        # Skip this wrapper and its immediate caller, exactly as stack()[2:8].
        rel = _production_consumer(sys._getframe(1).f_back, ROOT)
        if rel is not None:
            seen[key].add(rel)

    def get(key, *a, **k):
        _record(key)
        return orig_get(key, *a, **k)

    vsv.get = get
    try:
        rc = pytest.main(["tests", "-q", "-p", "no:cacheprovider", "--deselect", "tests/test_material_result_display_recovery.py"])
    finally:
        vsv.get = orig_get
    print(f"keys read by production modules: {len(seen)} of {len(vsv.keys())}; pytest rc={rc}")
    if rc != 0:
        print(f"Existing consumer map retained after failed verification: {OUT.name}")
        return 1
    from components.inputs.output_contract import atomic_json
    atomic_json(OUT, {k: sorted(v) for k, v in sorted(seen.items())})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
