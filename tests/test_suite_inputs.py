"""Solver-free checks of the registered motion loader with small synthetic files."""

import hashlib

import pytest

from tools.kobe_recovery import suite_inputs as source


def _fixture(root, monkeypatch, *, nested=False):
    rows = {}
    for event in source.EVENTS:
        for c in "AB":
            filename = f"{event}_{c}.txt"
            path = root / filename
            if nested:
                path = (
                    root
                    / source.CHECKOUT_EVENT_FOLDERS[event]
                    / source.CHECKOUT_COMPONENT_FILENAMES[c]
                )
                path.parent.mkdir(exist_ok=True)
            data = (
                f"Time Series matched accelerogram {event} {c}\n"
                "Time step: 0.005 s\nTime(sec) Acc(g)\n"
                "0 0\n0.005 " + ("-0.25" if c == "A" else "0.5") + "\n0.010 0\n"
            )
            extra = event == "Loma Prieta" and c == "B"
            if extra:
                data += "0.015 -0.1\n"
            path.write_bytes(data.encode())
            rows[event, c] = {
                "event": event,
                "component": c,
                "source_filename": filename,
                "matched_sha256": hashlib.sha256(data.encode()).hexdigest(),
                "matched_dt_s": "0.005",
                "matched_end_time_s": "0.015" if extra else "0.010",
                "matched_pga_g": "0.25" if c == "A" else "0.5",
            }
    monkeypatch.setattr(source, "register_rows", lambda: rows)
    return rows


@pytest.mark.parametrize("nested", [False, True])
def test_clocks_signs_swap_and_distinct_fingerprints(tmp_path, monkeypatch, nested):
    rows = _fixture(tmp_path, monkeypatch, nested=nested)
    suite = source.load_suite(tmp_path)
    assert len(suite) == 16
    assert len({record.x_sha256 for record in suite.values()}) == 16
    for event in source.EVENTS:
        xy, yx = suite[event, "XY"], suite[event, "YX"]
        assert xy.dt_s == yx.dt_s == 0.005
        assert xy.x_m_s2 == (0.0, -0.25 * 9.81, 0.0)
        assert xy.y_m_s2[1] == 0.5 * 9.81
        assert xy.x_m_s2 == yx.y_m_s2 and xy.y_m_s2 == yx.x_m_s2
        assert xy.x_sha256 == yx.y_sha256 == rows[event, "A"]["matched_sha256"]
        assert xy.y_sha256 == yx.x_sha256 == rows[event, "B"]["matched_sha256"]
    pair = source.load_pair(tmp_path, "Loma Prieta", "YX")
    assert pair == suite["Loma Prieta", "YX"]
    assert pair.end_times_s == (0.015, 0.010)
    assert pair.duration_s == 0.010
    assert len(pair.x_m_s2) == 4 and pair.x_m_s2[-1] == -0.1 * 9.81


def test_changed_bytes_even_with_same_pga_and_clock(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    file = tmp_path / "Kobe_A.txt"
    file.write_bytes(file.read_bytes().replace(b"-0.25", b"+0.25"))
    with pytest.raises(ValueError, match="SHA256_MISMATCH"):
        source.load_suite(tmp_path)


def test_bad_units_or_clock_and_missing_file(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    path = tmp_path / "Kobe_B.txt"
    data = path.read_bytes()
    for bad in [
        data.replace(b"Acc(g)", b"Acc(m/s2)"),
        data.replace(b"0.010", b"0.011"),
    ]:
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            source.load_pair(tmp_path, "Kobe", "XY")
    path.unlink()
    with pytest.raises(FileNotFoundError):
        source.load_pair(tmp_path, "Kobe", "XY")


@pytest.mark.parametrize("event,axis", [("Kobe", "XX"), ("Other", "YX")])
def test_unknown_pair_rejected(tmp_path, event, axis):
    with pytest.raises(ValueError):
        source.load_pair(tmp_path, event, axis)


def test_mixed_layout_rejected(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    (tmp_path / source.CHECKOUT_EVENT_FOLDERS["Kobe"]).mkdir()
    with pytest.raises(ValueError, match="one registered layout"):
        source.load_suite(tmp_path)


@pytest.mark.parametrize("unequal_dt", [False, True])
def test_individually_verified_records_still_require_compatible_clocks(
    tmp_path, monkeypatch, unequal_dt
):
    rows = _fixture(tmp_path, monkeypatch)
    path = tmp_path / "Kobe_B.txt"
    row = rows["Kobe", "B"]
    data = path.read_bytes()
    if unequal_dt:
        data = data.replace(b"0.010", b"0.020").replace(b"0.005", b"0.010")
        row.update(matched_dt_s="0.010", matched_end_time_s="0.020")
    else:
        data += b"0.015 0.01\n"
        row["matched_end_time_s"] = "0.015"
    row["matched_sha256"] = hashlib.sha256(data).hexdigest()
    path.write_bytes(data)
    with pytest.raises(ValueError, match="time steps differ|sample count difference"):
        source.load_pair(tmp_path, "Kobe", "YX")
