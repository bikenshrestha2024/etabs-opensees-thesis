"""CHS406 reduced FVD sizing checks. [REF docs/validation/CHS406_FVD.md]"""

import numpy as np
import pytest

from components.nbc105 import chs406_fvd as fvd
from components.sections import fvd_building_sizing as sizing


def test_layout_and_card():
    fvd._verify_links("M1", [])
    with pytest.raises(ValueError):
        fvd._verify_links("M6", [])
    legs = [
        {
            "axis": "X" if i < 8 else "Y",
            "storey": 13,
            "tag": i,
            "source_frame": i,
            "node_i": i,
            "node_j": i + 20,
            "cd_factor": 1,
            "parameters": sizing.damper_card(),
        }
        for i in range(20)
    ]
    fvd._verify_links("M2", legs)
    legs[0]["parameters"]["Cd"] = 5500
    with pytest.raises(ValueError):
        fvd._verify_links("M2", legs)


def test_reject_incomplete_pairs():
    with pytest.raises(ValueError):
        fvd._paired({})


def test_common_interval_and_hash(tmp_path):
    path = tmp_path / "samples"
    path.write_text("0\n1\n", encoding="ascii")
    sample = {
        "dt": 0.005,
        "npts": 2,
        "samples_path": path,
        "content_hash": fvd.sha256_file(path),
        "source_sha256": "example",
    }
    entries = [
        dict(sample, event=name, component=component)
        for name in [*range(7), "Loma Prieta"]
        for component in ("A", "B")
    ]
    longer = tmp_path / "longer"
    longer.write_text("0\n2\n3\n", encoding="ascii")
    entries[-1].update(
        npts=3, samples_path=longer, content_hash=fvd.sha256_file(longer)
    )
    waves, meta = fvd._paired(entries)
    assert meta[-1]["excluded"] == 1
    np.testing.assert_allclose(waves["Loma Prieta"][0][1], [9.81, 19.62])
    entries[-1]["dt"] = 0.01
    with pytest.raises(ValueError, match="unsynchronised"):
        fvd._paired(entries)
    entries[-1]["dt"] = 0.005
    longer.write_text("0\n2\n4\n", encoding="ascii")
    with pytest.raises(ValueError, match="changed motion"):
        fvd._paired(entries)


def test_envelope_tracks_separate_governing_cases():
    leg = {
        "tag": 1,
        "node_i": 1,
        "node_j": 2,
        "storey": 13,
        "source_frame": "1",
        "bay": "A",
        "axis": "X",
    }
    rows = [
        {
            "layout": "M2",
            "tag": 1,
            "cd": 5200,
            "event": i,
            "orientation": order,
            "factor": factor,
            "speed_m_s": 0.11 if i == 1 else 0.03,
            "force_kN": 2400 if i == 2 else 1100,
            "stroke_mm": 100 if i == 3 else 10,
            "drift_X_percent": 0.6,
            "drift_Y_percent": 0.7,
        }
        for i in range(8)
        for order in ("XY", "YX")
        for factor in sizing.FACTORS
    ]
    result = next(fvd._envelope([leg], rows))
    assert result["design_force_kN"] == pytest.approx(1.15 * 5200 * (1.3 * 0.11) ** 0.4)
    assert result["design_stroke_mm"] == 140
    assert not result["passes"]
    for i, key in enumerate(("speed_m_s", "force_kN", "stroke_mm"), 1):
        assert result[key + "_case"].startswith(f"{i} XY ")
    with pytest.raises(ValueError, match="incomplete device"):
        list(fvd._envelope([leg], rows[:-1]))


def test_priority_and_comparators():
    bases = {n: {"braces": 0, "links": []} for n in fvd.chs406.PRIORITY}
    rows = [
        {
            "layout": n,
            "factor": 1,
            "drift_X_percent": 1,
            "drift_Y_percent": 0.5,
            "roof_X_mm": 10,
            "roof_Y_mm": 8,
        }
        for n in bases
        for _ in range(16)
    ]
    result = list(fvd._comparisons(rows, bases))
    assert [r["layout"] for r in result[:4]] == ["M0", "M1", "M3", "M5"]
    assert [r["reference"] for r in result[-3:]] == ["M1", "M3", "M5"]
    with pytest.raises(ValueError, match="incomplete nominal suite"):
        list(fvd._comparisons(rows[:-1], bases))
