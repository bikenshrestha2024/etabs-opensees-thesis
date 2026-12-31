"""Check layout-specific reporting. [REF docs/source/tests/test_bar_pack.py.md]"""
import hashlib
import json

import pytest

from components.nonlinear_time_history import bar_pack


def _write(path, value):
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _case(tmp_path, *, layout="M2", model="model2", share=.3, trial="T1", name=None):
    root = tmp_path / trial / "Nonlinear_M0_M6"
    folder = root / f"Runs/OutriggerBeams{trial}_M2_Kocaeli_XY_ULS_1/M2_Kocaeli_XY_ULS_1"
    folder.mkdir(parents=True)
    (root / "Linear").mkdir()
    _write(root.parent / bar_pack.LINEAR, {"wrong": "original M5"})
    _write(folder.parent / bar_pack.LINEAR, {"wrong": "unbound compact copy"})
    case = dict(model_sha256="model2", config_sha256="config2")
    study = f"OutriggerBeams{trial}"
    source = root / f"Linear/{trial}_M2_AISC.json"
    design = dict(name=f"{name or trial}_{layout}", model_sha256=model, share=share,
                  beams=[], beams_present_bars=[dict(beam="517", zone="END", use=.67, z_m=99.6, extra="omit")],
                  columns=[dict(segment=23, z_m=4., N_kN=123.)], columns_present_bars=[dict(column="8", use=.59)])
    design_hash = _write(source, design)
    setup = _write(root / "Setup.json", dict(study=study, cases={"M2": case}, design_sha256={"M2": design_hash}))
    inputs = _write(folder / "Inputs.json", dict(layout="M2", **case))
    _write(folder.parent / "Identity.json", dict(
        setup_sha256=setup, inputs_sha256=inputs,
        job=dict(study=study, id=folder.parent.name, layout="M2", **case),
        binding=dict(job=folder.parent.name, inputs_sha256=inputs, **case)))
    return root, folder, source


def test_common_rows_ignore_unbound_copies(tmp_path):
    root, folder, _ = _case(tmp_path)
    result = bar_pack.linear_results(folder)
    assert result["columns"][0]["N_kN"] == 123.
    assert result["beams_present_bars"] == [dict(beam="517", zone="END", use=.67, z_m=99.6)]
    assert (folder.parent / bar_pack.LINEAR).read_text() == '{"wrong": "unbound compact copy"}'
    assert bar_pack.linear_results(root.parent / "Nonlinear/Runs/original/interval") == {"wrong": "original M5"}


def test_common_rows_of_the_final_sizes(tmp_path):
    """The queue with the final sizes is Trial 3. Its first finished run was refused on 31 December 2026 because only Trial 1 was known."""
    _, folder, _ = _case(tmp_path, trial="T3")
    assert bar_pack.linear_results(folder)["columns"][0]["N_kN"] == 123.


def test_a_run_reads_the_set_of_bars_it_used(tmp_path):
    """Since 1 January 2027 the queue folder holds a second set of bars in ``Line_Bars``. Older runs keep the first one."""
    root, folder, source = _case(tmp_path, trial="T3")
    second = root / bar_pack.SECOND_BARS
    (second / "Linear").mkdir(parents=True)
    design = json.loads(source.read_bytes())
    design["columns_present_bars"][0]["use"] = .41
    digest = _write(second / "Linear" / source.name, design)
    setup = json.loads((root / "Setup.json").read_bytes())
    later = _write(second / "Setup.json", dict(setup, design_sha256={"M2": digest}))
    assert bar_pack.linear_results(folder)["columns_present_bars"][0]["use"] == .59 and bar_pack.bar_set(folder) == "first"
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    _write(folder.parent / "Identity.json", dict(identity, setup_sha256=later))
    assert bar_pack.linear_results(folder)["columns_present_bars"][0]["use"] == .41 and bar_pack.bar_set(folder) == "second"


def test_common_rows_never_mix_two_trials(tmp_path):
    root, folder, _ = _case(tmp_path, trial="T3", name="T1")
    with pytest.raises(ValueError, match="matching layout"):
        bar_pack.linear_results(folder)
    setup = json.loads((root / "Setup.json").read_bytes())
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    identity["setup_sha256"] = _write(root / "Setup.json", dict(setup, study="OutriggerBeamsT1"))
    _write(folder.parent / "Identity.json", identity)
    with pytest.raises(ValueError, match="identity mismatch"):
        bar_pack.linear_results(folder)


@pytest.mark.parametrize("where", ["design", "inputs", "setup", "missing"])
def test_common_rows_refuse_missing_or_changed_files(tmp_path, where):
    root, folder, source = _case(tmp_path)
    if where == "missing":
        source.unlink()
        with pytest.raises(FileNotFoundError):
            bar_pack.linear_results(folder)
        return
    path = {"design": source, "inputs": folder / "Inputs.json", "setup": root / "Setup.json"}[where]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Changed evidence"):
        bar_pack.linear_results(folder)


@pytest.mark.parametrize("changes", [dict(layout="M5"), dict(model="other"), dict(share=0.), dict(name="T3")])
def test_common_rows_require_matching_primary_design(tmp_path, changes):
    _, folder, _ = _case(tmp_path, **changes)
    with pytest.raises(ValueError, match="matching layout"):
        bar_pack.linear_results(folder)


def test_corrected_zones_only_for_pinned_setup(tmp_path, monkeypatch):
    root, folder, source = _case(tmp_path)
    revised = json.loads(source.read_bytes())
    revised["beams_present_bars"][0]["use"] = .83
    monkeypatch.setattr(bar_pack, "_REVISED_DESIGNS", {"M2": _write(source, revised)})
    with pytest.raises(ValueError, match="Changed evidence"):
        bar_pack.linear_results(folder)
    monkeypatch.setattr(bar_pack, "_ORIGINAL_SETUP", hashlib.sha256((root / "Setup.json").read_bytes()).hexdigest())
    assert bar_pack.linear_results(folder)["beams_present_bars"][0]["use"] == .83
