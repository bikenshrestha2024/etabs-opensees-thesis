"""CHS457 apex actions and coaxial pin. [REF docs/validation/CHS457_END.md]"""

from pathlib import Path

import numpy as np
import pytest

from components.nbc105 import chs457_end as m


def test_pin_is_centred_and_limit_states_remain_separate():
    d = m.detail(m.GUARD)
    assert d["stack_mm"] == 330
    assert d["eye_index"] == pytest.approx(0.889397569)
    assert d["pin_index"] == pytest.approx(0.892287121)
    assert d["neck_index"] > 1 > d["shoulder_index"]
    assert d["release"] == "OPEN"
    assert m.detail(100.0)["pin_index"] == pytest.approx(
        m.detail(200.0)["pin_index"] / 2
    )
    with pytest.raises(ValueError):
        m.detail(float("nan"))


def test_signed_pair_and_spectrum_are_distinct():
    g = np.array([[-30.0, 0.0, -38.0], [30.0, 0.0, -38.0]])
    assert m._resultant(g, np.zeros_like(g)) == pytest.approx([0, 0, 76])
    assert m._resultant(g, np.abs(g)) == pytest.approx([60, 0, 152])
    with pytest.raises(ValueError):
        m._resultant(g, g)


def test_public_pair_replay():
    folder = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/End"
    data = m.rows(folder / "Actions.csv")
    assert (
        len(data)
        == len({(r["layout"], r["apex"], r["case"]) for r in data})
        == 148 * 46
    )
    checks = m.replay(data)
    assert len(checks) == 5 * 7
    assert max(
        r["leg_kN"] for r in checks if r["action"] == "ESM_ULS"
    ) == pytest.approx(7068.61712)
    assert all(r["release"] == "OPEN" for r in checks)
    with pytest.raises(ValueError):
        m.replay(data[:-1] + [data[0]])


def test_variant_passes_original_geometry_and_separate_actions(tmp_path, monkeypatch):
    study = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457"
    geometry = tmp_path / "original"

    def verify(source, folder, name, *, geometry):
        assert folder == study and geometry == tmp_path / "original" and name == "M1"
        raise ValueError("missing verified domain")

    monkeypatch.setattr(m.ff, "verify", verify)
    with pytest.raises(ValueError, match="missing verified domain"):
        m.build(study, tmp_path / "End", geometry=geometry)
    assert not (tmp_path / "End").exists()
