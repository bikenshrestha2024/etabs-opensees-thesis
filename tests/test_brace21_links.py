"""Read-only checks for the B21 link schedule. [REF docs/source/tests/test_brace21_links.py.md]"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/validation/20261230_OUTRIGGER_BEAMS"))
import brace21_links as links


def test_uses_only_21_mm_storey_25_targets():
    cases = links._receivers()
    changed = {key for key, r in cases.items() if float(r["trial_pitch_mm"]) == 75}
    assert len(cases) == 168
    assert len(changed) == 74
    assert len({beam for beam, _ in changed}) == 26
    assert ("577", "START") in changed
    assert all(cases[k]["storey"] == "25" for k in changed)


def test_tighten_does_not_mutate_a_shared_section():
    frames = links._reader()
    cage = ("BEAM", 950., 1150., 45., [(-424., 518., 804.), (424., 518., 804.)],
            25., 12., 100., 16., 6, 5)
    code = frames.ident(frames.signature(cage))[:16]
    old = {k: str(v) for k, v in frames.row_record(code, cage).items()}
    expected = dict(cage=code, legs="6", link_mm="12")
    new = links._tighten(frames, old, expected)
    assert old["pitch_mm"] == "100.0" and new["pitch_mm"] == "75.0"
    assert {k for k in old if old[k] != new[k]} == {"id", "pitch_mm"}
    assert new["id"] == frames.ident(frames.signature((*cage[:7], 75., *cage[8:])))[:16]
    for key, value in (("pitch_mm", "75"), ("legs_y", "4"), ("width_mm", "1175"),
                       ("fibres_y_z_mm_area_mm2", json.dumps([[1, 1, 1]]))):
        with pytest.raises(ValueError):
            links._tighten(frames, dict(old, **{key: value}), expected)


def test_refuse_stale_or_existing_folders(tmp_path):
    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir()
    (source / "Digest.json").write_text("{}")
    with pytest.raises(ValueError):
        links.build(source, target)
    assert not target.exists()
    with pytest.raises(FileExistsError):
        links.build(source, source)
