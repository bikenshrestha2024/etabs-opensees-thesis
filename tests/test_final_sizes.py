"""The beam sizes of Trial 3: one rule for every layout. [REF docs/validation/20261230_FINAL_SIZES/README.md]"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "docs/validation/20261230_FINAL_SIZES/build_sizes.py"


@pytest.fixture(scope="module")
def sizes():
    spec = importlib.util.spec_from_file_location("build_sizes", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ordinary_beams_are_shallower_only_above_the_outrigger(sizes):
    assert sizes.size_at(47.9, (650, 1050)) == (650, 1050)
    assert sizes.size_at(48., (650, 1050)) == (650, 1050)
    assert sizes.size_at(55.8, (650, 1050)) == sizes.size_at(95.8, (650, 1050)) == (650, 950)
    assert sizes.size_at(99.6, (650, 1050)) == (650, 1050)


@pytest.mark.parametrize("now", [(800, 1050), (900, 1150), (950, 1150), (1100, 1150)])
def test_every_wide_beam_gets_the_same_size(sizes, now):
    assert {sizes.size_at(z, now) for z in (48., 51.8, 99.6)} == {(950, 1150)}


def test_a_wide_beam_elsewhere_is_an_error(sizes):
    with pytest.raises(ValueError, match="storey"):
        sizes.size_at(20., (800, 1050))


@pytest.fixture(scope="module")
def checks():
    spec = importlib.util.spec_from_file_location("check_trials", SCRIPT.parents[1] / "20261230_OUTRIGGER_BEAMS/check_trials.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tables(folder, depth):
    (folder / "Sections.csv").write_text(f"id,kind,width_mm,depth_mm\na,BEAM,650,{depth}\nc,COLUMN,1300,1300\n", "utf8")
    (folder / "Map.csv").write_text("kind,member,zone,matched_id\nBEAM,7,START,a\nCOLUMN,9,,c\n", "utf8")
    return folder


def test_bars_of_another_beam_size_are_found(checks, tmp_path):
    beams = [dict(beam="7", width_mm=650., depth_mm=950.)]
    assert checks.resized(beams, _tables(tmp_path, 1050)) == {"7"}
    assert checks.resized(beams, _tables(tmp_path, 950)) == set()


def test_a_joint_is_checked_with_the_bars_that_are_there(checks):
    """Two columns and one beam of 6 m at the lower joint. The numbers follow by hand from Annex A 4.4.1.2 and 4.4.4."""
    from types import SimpleNamespace

    import numpy as np

    nodes = {"1": [0, 0, 0], "2": [0, 0, 4], "3": [0, 0, 8], "4": [6, 0, 4]}
    frames = [dict(category="COLUMN", nodes=[1, 2], length=4.), dict(category="COLUMN", nodes=[2, 3], length=4.), dict(category="BEAM", nodes=[2, 4], length=6., basis=[[1, 0, 0]])]
    bars = [[-576. if i % 2 else 576., 576. - 1152. * (i // 2) / 9, 36.] for i in range(20)]
    cages = [dict(cage="A", segment=s, storey=s + 1, column="c", size_mm=1300., x_m=0., y_m=0., section_bar_centres_mm=bars, hoops=dict(spacing_mm=100., legs=6, hoop_mm=12.)) for s in (0, 1)]
    actions = SimpleNamespace(names=["ULS_E"], sets=lambda which, at, parts: (np.zeros((2, 3)), np.array([0, 0])))
    end = dict(beam="7", zone="START", segments=[2], width_mm=650., depth_mm=950., Mr_hogging_kNm=2000., Mr_sagging_kNm=1500., top_mm2=6000., bottom_mm2=4000.)
    low, = checks.installed_joints(dict(nodes=nodes, frames=frames), actions, {0: 0, 1: 1}, [end], cages)
    assert low["beam_moment_kNm"] == 2000 and not low["roof"] and low["strong_column"] == "PASS"
    assert low["joint_shear_kN"] == pytest.approx(1.25 * 550 * 6000 / 1e3 - checks_overstrength() * 2000 / 4)
    weak, = checks.installed_joints(dict(nodes=nodes, frames=frames), actions, {0: 0, 1: 1}, [dict(end, Mr_hogging_kNm=1e5)], cages)
    assert weak["strong_column"] == "FAIL" and checks.joint_result(weak)["reason"] == "STRONG_COLUMN"


def checks_overstrength():
    from components.nbc105 import rc_section_design as rc
    return rc.OVERSTRENGTH


def test_dampers_of_trial_1_need_the_same_frame(tmp_path, monkeypatch):
    sys.path.insert(0, str(SCRIPT.parent.parent / "20261230_OUTRIGGER_BEAMS"))
    import studio_and_revit as files
    from components.model import damper_hosts

    def case(name, *, brace=(1, 2), node=0., host="F1", beam=1.05):
        folder = tmp_path / name / "Cases/M2"
        folder.mkdir(parents=True)
        frames = [dict(object="F1", category="BRACE", nodes=list(brace), properties=dict(round_m=[.4064, .02])), dict(object="B1", category="BEAM", nodes=[1, 3], properties=dict(depth=beam))]
        raw = json.dumps(dict(nodes={"1": [node, 0, 0]}, frames=frames)).encode()
        (folder / files.MODEL).write_bytes(raw)
        review = damper_hosts.review_path(folder, hashlib.sha256(raw).hexdigest())
        review.parent.mkdir(parents=True)
        review.write_text(json.dumps(dict(proposed=[dict(source_frame=host)])), "utf8")
        return folder

    old = case("T1")
    files.same_dampers(case("T3", beam=.95), old)                   # another beam is allowed
    for number, change in enumerate((dict(brace=(1, 4)), dict(node=.1), dict(host="F2"))):
        with pytest.raises(ValueError, match="differ from Trial 1"):
            files.same_dampers(case(f"X{number}", **change), old)
