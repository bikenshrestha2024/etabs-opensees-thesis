"""Differential caller attribution checks for the register runtime audit."""
import inspect
import sys
from pathlib import Path
from unittest.mock import patch

from tools import build_register_consumer_map as audit


def _old(root):
    for fr in inspect.stack()[2:8]:
        try:
            rel = Path(fr.filename).resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel.startswith(("tests/", "tools/")) or rel.endswith("verified_source_values.py"):
            continue
        return rel
    return None


def _new(root):
    return audit._production_consumer(sys._getframe(1).f_back, root)


def _call_chain(root, filenames, probe):
    # The last entry is closest to the probe. Real frame filenames and the
    # old inspect.stack implementation provide an independent oracle.
    func = probe
    for filename in reversed(filenames):
        namespace = {"next_call": func}
        exec(compile("def call(root):\n    return next_call(root)\n", str(filename), "exec"), namespace)
        func = namespace["call"]
    return func(root)


def test_frame_walk_matches_previous_six_candidate_window(tmp_path):
    root = tmp_path.resolve()
    skip = [root / "tests" / "x.py", root / "tools" / "x.py",
            root / "components" / "verified_source_values.py",
            root.parent / "external.py"]
    prod = root / "components" / "runner.py"
    # The first frame is skipped as the wrapper, followed by six candidates.
    for chain in ([skip[0], prod], [skip[0], *skip, prod],
                  [skip[0], *skip, skip[0], prod],
                  [skip[0], *skip, skip[0], skip[1], prod],
                  [skip[0], *skip, skip[0], skip[1], skip[2], prod],
                  [skip[0]], []):
        assert _call_chain(root, chain, _new) == _call_chain(root, chain, _old)


def test_accessor_restored_when_pytest_raises():
    import pytest
    from components.sections import verified_source_values as vsv
    orig = vsv.get
    with patch.object(pytest, "main", side_effect=RuntimeError("test interruption")):
        with pytest.raises(RuntimeError, match="test interruption"):
            audit.main()
    assert vsv.get is orig
