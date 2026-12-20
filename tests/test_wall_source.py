"""Isolated patch and artifact identity checks."""

import pytest

from tools.kobe_recovery import wall_runtime as runtime
from tools.kobe_recovery import wall_source as patch


def test_source_branch_and_tangent():
    text = ["\n"] * 850
    text[381:383] = ["taun = taunt * lam;\n", "taup = taupt * lam;\n"]
    text[405] = "lam = 0.0;\n"
    text[806] = "if (LDeps > 0.0) {\n"
    fixed = patch.corrected("".join(text))
    assert "taun = taunt;" in fixed and "taup = taupt;" in fixed
    assert "if (lam > 0.0)" in fixed
    for wrong in (fixed, "", fixed.replace("lam = 0.0;", "")):
        with pytest.raises(ValueError):
            patch.corrected(wrong)


def test_identity_requires_both_files_and_revision(tmp_path):
    base = tmp_path / "bin"
    base.mkdir()
    rev = tmp_path / "REVISION"
    rev.write_text(patch.REVISION + "\n")
    binary = base / "opensees.pyd"
    lib = base / "libiomp5md.dll"
    binary.write_bytes(b"x")
    lib.write_bytes(b"y")
    checks = (runtime.sha(binary), runtime.sha(lib))
    assert runtime.verify(tmp_path, *checks) == binary.resolve()
    for path in (rev, binary, lib):
        value = path.read_bytes()
        path.write_bytes(b"changed")
        with pytest.raises(ValueError):
            runtime.verify(tmp_path, *checks)
        path.write_bytes(value)


def test_damage_only_control_is_scoped():
    from tools.kobe_recovery import m6_joint_inertia as inertia

    common = (33541020.0, 0.2, 3270.817)
    web = inertia.damage_fit(common, 36, 0.002, all_cards=False, bn_bounds=(0.5, 1.49))
    assert web[3] == pytest.approx(26759.734832)
    assert web[4] == 0.0 and inertia.calibration.BETA == 0.6
    assert inertia.damage_fit(common, 48, 0.005, all_cards=False)[4] == 0.6
    assert inertia.damage_fit(common, 48, 0.005, all_cards=True)[4:7] == [0.0, 0.5, 1.0]
