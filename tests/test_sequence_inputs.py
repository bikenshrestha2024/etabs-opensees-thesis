"""Solver-free raw-g sequence tests using the shared synthetic Soil C fixture."""

import os

import pytest
from test_suite_inputs import _fixture

from tools.kobe_recovery import sequence_inputs as sequences
from tools.kobe_recovery import suite_inputs


@pytest.mark.parametrize("nested", [True, False])
def test_original_values_identity_and_orientation(tmp_path, monkeypatch, nested):
    register = _fixture(tmp_path, monkeypatch, nested=nested)
    cases = sequences.load_cases(tmp_path)
    assert [(m.event, m.orientation) for m in cases] == [
        (name, axis) for name in suite_inputs.EVENTS for axis in ("XY", "YX")
    ]
    for xy, yx in zip(cases[::2], cases[1::2], strict=True):
        a, b = (register[xy.event, c] for c in "AB")
        assert xy.x_g == yx.y_g == (0.0, -0.25, 0.0)
        assert xy.y_g is yx.x_g
        assert xy.y_g[:3] == (0.0, 0.5, 0.0)
        assert xy.x_sha256 == yx.y_sha256 == a["matched_sha256"]
        assert xy.y_sha256 == yx.x_sha256 == b["matched_sha256"]
        assert xy.x_filename == yx.y_filename == a["source_filename"]
        assert xy.y_filename == yx.x_filename == b["source_filename"]
        assert xy.dt_s == yx.dt_s == 0.005
        assert xy.steps == yx.steps == 2
        assert xy.duration_s == yx.duration_s == 0.01
        assert bool(xy.review_required) == (xy.event in ("Gorkha", "Loma Prieta"))
    loma = cases[-1]
    assert loma.samples_xy == (4, 3) and loma.x_g[-1] == -0.1
    assert loma.metadata()["ends_xy_s"] == (0.015, 0.01)
    assert loma.metadata()["units"] == "g"
    assert "x_g" not in loma.metadata()


def test_last_file_change_rejects_entire_suite(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    path = tmp_path / "Loma Prieta_B.txt"
    path.write_bytes(path.read_bytes().replace(b"-0.1", b"+0.1"))
    with pytest.raises(ValueError, match="SHA256_MISMATCH"):
        sequences.load_cases(tmp_path)


def test_ambiguous_layout(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    (tmp_path / suite_inputs.CHECKOUT_EVENT_FOLDERS["Gorkha"]).mkdir()
    with pytest.raises(ValueError, match="one registered layout"):
        sequences.load_cases(tmp_path)


@pytest.mark.skipif(
    "M6_SOIL_C_RECORDS" not in os.environ, reason="Local registered motions"
)
def test_original_matched_against_registered_si_loader():
    root = os.environ["M6_SOIL_C_RECORDS"]
    si = suite_inputs.load_suite(root)
    cases = sequences.load_cases(root)
    assert len(cases) == len(si) == 16
    for m in cases:
        other = si[m.event, m.orientation]
        assert m.samples_xy == (len(other.x_m_s2), len(other.y_m_s2))
        assert m.duration_s == pytest.approx(other.duration_s, abs=1e-10)
        assert tuple(v * 9.81 for v in m.x_g) == other.x_m_s2
        assert tuple(v * 9.81 for v in m.y_g) == other.y_m_s2
