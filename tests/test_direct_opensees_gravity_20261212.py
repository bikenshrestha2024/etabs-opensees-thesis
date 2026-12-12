"""Direct OpenSees gravity entry is separated from the ETABS comparison workflow (no ETABS file, EDB, table, GUI)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
from components.shared.execution_mode_boundary import DIRECT_OPENSEES_MODULES, DIRECT_PACKAGES, ETABS_COMPARISON_MODULES, FORBIDDEN_FOR_DIRECT

ETABS_SIDE = FORBIDDEN_FOR_DIRECT[:-1]


def _loaded_after(statement):
    code = f"import sys, json; sys.path.insert(0, {str(ROOT)!r}); {statement}; print(json.dumps(sorted(sys.modules)))"
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout.splitlines()[-1])


def test_direct_entry_imports_no_etabs_comparison_or_gui_module():
    mods = _loaded_after("import components.gravity.direct_opensees, components.gravity.runner_source, "
                         "components.model.input_identity, components.model.support_case_contract")
    bad = [m for m in mods if any(k in m for k in ETABS_SIDE) or m.startswith("tkinter")]
    assert bad == []


def test_gravity_model_assembly_import_stays_free_of_etabs_comparison_modules():
    mods = _loaded_after("import components.model.assembly")
    bad = [m for m in mods if any(k in m for k in ETABS_SIDE) or m.startswith("tkinter")]
    assert bad == []


def test_direct_source_text_names_no_etabs_side_module():
    text = (ROOT / "components/gravity/direct_opensees.py").read_text(encoding="utf-8")
    code = "\n".join(l for l in text.splitlines() if l.lstrip().startswith(("import ", "from ")) or " import " in l)
    assert not any(k in code for k in ETABS_SIDE)


def test_physical_32_constant_is_shared_not_duplicated():
    from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32 as a
    from components.model.support_case_contract import PROJECT_PRIMARY_32 as b
    assert a is b and len(b) == 32


def test_prepare_rejects_missing_model_and_bad_case(tmp_path):
    from components.gravity import direct_opensees as d
    with pytest.raises(ValueError):
        d.prepare_direct_gravity(tmp_path / "m.py", support_case="BAD")
    with pytest.raises(FileNotFoundError):
        d.prepare_direct_gravity(tmp_path / "m.py")
    (tmp_path / "m.py").write_text("x=1\n")
    with pytest.raises(FileNotFoundError, match="Model_Data"):
        d.prepare_direct_gravity(tmp_path / "m.py")


def test_runner_text_reads_only_the_model_folder():
    from components.gravity.runner_source import runner_source
    text = runner_source(Path("/m/OpenSees_Complete_Gravity_Model.py"), Path("/o/r.json"), [1, 2], 10.0, 5)
    assert "EDB" not in text and "etabs_table" not in text.lower()


def test_runner_passes_requested_profile_to_generated_model(tmp_path, monkeypatch):
    from components.gravity.runner_source import runner_source

    model = tmp_path / "OpenSees_Complete_Gravity_Model.py"
    result = tmp_path / "result.json"
    runner = tmp_path / "run.py"
    model.write_text(
        "import os\nfrom pathlib import Path\n"
        "profile = os.environ.setdefault('OPENSEES_GRAVITY_PROFILE', 'GRAVITY_1.0D_1.0L')\n"
        "Path(__file__).with_suffix('.profile').write_text(profile)\n"
        "raise RuntimeError('Stop before importing the solver')\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENSEES_GRAVITY_PROFILE", "GRAVITY_1.0D_1.0L")
    runner.write_text(
        runner_source(model, result, [1], 10.0, 5, profile="AS_CONFIGURED"),
        encoding="utf-8",
    )
    subprocess.run([sys.executable, str(runner)], check=False, capture_output=True)
    assert model.with_suffix(".profile").read_text() == "AS_CONFIGURED"
    assert json.loads(result.read_text())["error"] == "Stop before importing the solver"


@pytest.mark.parametrize("module", DIRECT_OPENSEES_MODULES)
def test_every_registered_direct_module_loads_without_etabs_or_gui_modules(module):
    mods = _loaded_after(f"import {module}")
    assert [m for m in mods if any(k in m for k in FORBIDDEN_FOR_DIRECT)] == []


def test_the_two_registries_are_disjoint_and_importable_paths():
    assert not set(DIRECT_OPENSEES_MODULES) & set(ETABS_COMPARISON_MODULES)
    for m in DIRECT_OPENSEES_MODULES + ETABS_COMPARISON_MODULES:
        assert (ROOT / (m.replace(".", "/") + ".py")).is_file(), m


def _package_modules():
    names = []
    for pkg in DIRECT_PACKAGES:
        for f in sorted((ROOT / "components" / pkg).glob("*.py")):
            if f.stem != "__init__":
                names.append(f"components.{pkg}.{f.stem}")
    return [n for n in names if n not in ETABS_COMPARISON_MODULES]


def test_every_analysis_package_module_loads_without_etabs_comparison_or_gui_modules():
    """Whole-package form of the boundary: any module that does import cleanly must stay clean (GUI facades that need root launchers fail to import and are skipped)."""
    from concurrent.futures import ThreadPoolExecutor

    def check(module):
        code = f"import sys, json; sys.path.insert(0, {str(ROOT)!r}); import {module}; print(json.dumps(sorted(sys.modules)))"
        out = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True)
        if out.returncode:
            return module, None
        mods = json.loads(out.stdout.splitlines()[-1])
        return module, [m for m in mods if any(k in m for k in FORBIDDEN_FOR_DIRECT) and m != module]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(check, _package_modules()))
    assert sum(r is not None for _, r in results) > 80
    assert {m: r for m, r in results if r} == {}
