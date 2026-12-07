"""Differential caller attribution checks for the register runtime audit."""
import inspect
import json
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


def test_generated_frame_names_are_not_production_paths(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.chdir(root)
    test_file = root / "tests" / "reader.py"
    prod = root / "components" / "runner.py"
    assert _call_chain(root, [prod, "<frozen runpy>", test_file], _new) == "components/runner.py"


def test_generic_lookup_is_attributed_to_its_caller(tmp_path, monkeypatch):
    import pytest
    from components.sections import literature_parameter_sets as parameters

    def run_tests(_args):
        parameters.family("aguaguina2019.ca")
        parameters.ozkaya2026_device()
        return 0

    output = tmp_path / "map.json"
    monkeypatch.setattr(audit, "OUT", output)
    monkeypatch.setattr(pytest, "main", run_tests)
    assert audit.main() == 0
    observed = json.loads(output.read_text(encoding="utf-8"))
    assert not any(key.startswith("aguaguina2019.") for key in observed)
    assert observed["ozkaya2026.fvd.C_printed_kN_per_mps_alpha"] == ["components/sections/literature_parameter_sets.py"]
