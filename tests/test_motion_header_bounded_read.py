"""Verify decoded-prefix equivalence and unchanged complete record checks."""
import random

import pytest

from components.inputs.records import (
    _enforce_matched_scale,
    _read_manifest_component,
    _read_record_header,
    _requires_unit_only_path_scale,
)


def test_header_matches_old_decoded_prefix(tmp_path):
    path = tmp_path / "record.txt"
    rng = random.Random(1928)
    for i in range(120):
        raw = bytes(rng.randrange(256) for _ in range(rng.randrange(25000)))
        path.write_bytes((b"\xef\xbb\xbf" if i % 2 else b"") + raw + b"\r\n\r")
        old = path.read_text(encoding="utf-8-sig", errors="replace")
        for limit in (0, 1, 4000, 4096, 8191):
            assert _read_record_header(path, limit) == old[:limit]


def test_header_boundary_and_full_body_still_validated(tmp_path):
    path = tmp_path / "record.txt"
    marker = "Time Series matched accelerogram"
    for pos in (4096-len(marker), 4097-len(marker)):
        path.write_text(" " * pos + marker + "\n" + "0 " * 10000,
                        encoding="utf-8")
        expected = marker.lower() in path.read_text(
            encoding="utf-8-sig", errors="replace")[:4096].lower()
        assert _requires_unit_only_path_scale(path) == expected
    path.write_text(marker + "\nTime Step: .005\nTime(sec) Acc(g)\n"
                    + "".join(f"{i*.005:.6f} 0\n" for i in range(1000))
                    + "malformed trailing sample\n", encoding="utf-8")
    with pytest.raises(ValueError, match="extra scale=1.0"):
        _enforce_matched_scale(1.2, path)
    with pytest.raises(ValueError, match="Expected exactly two numeric fields|Invalid time/acceleration"):
        _read_manifest_component(path, .005, "g")


def test_both_waveform_formats_and_mixed_pair(tmp_path):
    matched = tmp_path / "matched.txt"
    matched.write_bytes(b"\xef\xbb\xbfTime Series matched accelerogram\r\n"
                        b"Time Step: .005\r\nTime(sec) Acc(g)\r\n"
                        b"0 0\r\n.005 .1\r\n.01 -.1\r\n")
    plain = tmp_path / "plain.txt"
    plain.write_text("0 .1 -.1\n", encoding="utf-8")
    assert _read_manifest_component(matched, .005, "g") == ([0., .1, -.1], .005, "g")
    assert _read_manifest_component(plain, .005, "g") == ([0., .1, -.1], .005, "g")
    with pytest.raises(ValueError, match="Mixed original"):
        _requires_unit_only_path_scale(matched, plain)
    with pytest.raises(ValueError, match="Manifest dt"):
        _read_manifest_component(matched, .01, "g")
