import pytest

from components.model import assembly, case_runtime as cr


def _case(tmp_path):
    active, case = tmp_path / "active", tmp_path / "case"
    for root, body in ((active, b"new = 1\n"), (case / cr.RUNTIME, b"old = 1\r\n")):
        (root / "components/model").mkdir(parents=True)
        (root / "components/model/a.py").write_bytes(body)
        (root / "components/same.py").write_bytes(b"x = 1\r\n" if root is active else b"x = 1\n")
    (active / "components/added.py").write_text("y = 1\n")
    for name in cr.MODEL_FILES:
        (case / name).write_text("{}")
    return active, case


def _copy(active, case):
    import shutil
    shutil.copytree(active / "components", case / cr.RUNTIME / "components")


def test_outdated_code_is_listed_without_line_ending_noise(tmp_path):
    active, case = _case(tmp_path)
    assert cr.outdated_files(case, active) == ["added.py", "model/a.py"]
    assert cr.outdated_files(tmp_path / "no_bundle", active) == []


def test_update_archives_the_old_code_and_keeps_the_model(tmp_path, monkeypatch):
    active, case = _case(tmp_path)
    monkeypatch.setattr(assembly, "package_runtime", _copy)
    archive = cr.update_case_runtime(case, active)
    assert cr.outdated_files(case, active) == []
    assert (archive / "components/model/a.py").read_bytes() == b"old = 1\r\n"


@pytest.mark.parametrize("fault", ["copy", "model"])
def test_failed_update_restores_the_old_code(tmp_path, monkeypatch, fault):
    active, case = _case(tmp_path)

    def broken(source, folder):
        _copy(source, folder)
        if fault == "copy":
            raise OSError("disk full")
        (case / cr.MODEL_FILES[0]).write_text("[]")

    monkeypatch.setattr(assembly, "package_runtime", broken)
    with pytest.raises((OSError, RuntimeError)):
        cr.update_case_runtime(case, active)
    assert (case / cr.RUNTIME / "components/model/a.py").read_bytes() == b"old = 1\r\n"
    assert not (case / cr.RUNTIME / "components/added.py").exists()


def test_bundled_linear_design_has_rating_dependencies(tmp_path):
    """An M0 design still imports the rating module without a GUI or global checkout."""
    import subprocess
    import sys
    from pathlib import Path

    directory = assembly.package_runtime(Path(__file__).resolve().parents[1], tmp_path)
    check = """import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from components.sections import damper_sizing, retained_fvd
from tools.kobe_recovery import inverted_design
assert Path.cwd() in Path(inverted_design.__file__).parents
assert len(list(retained_fvd.grid())) == 18
"""
    subprocess.run([sys.executable, "-I", "-c", check], cwd=directory, check=True)
