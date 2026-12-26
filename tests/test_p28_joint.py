"""Interaction, capture and release boundaries on the isolated P28 trials."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import p28_joint as joint
from components.nbc105 import p28_joint_audit as audit
from components.nbc105 import p28_joint_report as report
from components.nbc105.p28_interaction import JOINT_TRIALS, TRIALS, rib_section


def test_balanced_factorial_and_unaltered_baseline():
    pairs = list(joint.cases())
    assert len(pairs) == len(set(pairs)) == 18
    assert not TRIALS.keys() & JOINT_TRIALS.keys()
    for trial, (brace, plate, b, t) in JOINT_TRIALS.items():
        names = {n for key, n in pairs if key == trial}
        assert names == (set(report.NAMES) if brace == plate else {"M1", "M6"})
        end = 18 if brace == 0.90 else 6
        assert 1 / (1 + 2 / end) == pytest.approx(brace)
        assert rib_section(b, t)[0] == 26416
    assert rib_section(84, 15)[1] > rib_section(45, 14)[1] > rib_section(70, 18)[1]


def test_fixed_component_difference_of_differences():
    values = {"P28": 200, "B90P90": 180, "B90P75": 210, "B75P90": 170, "B75P75": 206}
    r = report.change(values)
    assert (r["brace_effect_pct"], r["plate_effect_pct"], r["cross_pct"]) == (-5, 15, 3)
    for bad in [dict(values, P28=0), dict(values, B75P75=float("nan")), {}]:
        with pytest.raises(ValueError):
            report.change(bad)


def test_cuts_keep_rc_sign_at_the_governing_steel_case(tmp_path):
    for state, total in (("ULS", 16), ("SLS", 8)):
        for n in range(total):
            # The RC maximum at step zero must never be combined with steel at step one.
            v = [-2, 3, -10] if n == 1 else [57, 66, 2]
            np.savez(
                tmp_path / f"ESM_{state}_{n:02d}_domain.npz",
                tags=[12, 13],
                sizes=[2, 1],
                global_end_forces=v,
            )
    panels = [{"pattern": "a", "panel": "P28-X"}]
    coupon = {
        ("a", "Edge40"): {
            "upper_kN": 20,
            "upper_stud_use": 1.4,
            "peak_edge_resultant_kN_mm": 8,
            "upper_peak_slip_mm": 0.1,
        }
    }

    def run(idx=0):
        return list(
            audit.recover(
                tmp_path,
                [[(12, 0), (12, 1)], [(13, idx)]],
                panels,
                coupon,
                "B90P90",
                "M1",
            )
        )

    assert [r["sum_kN"] for r in run()] == [-9, -9]
    assert all(
        r["stud_projection"] == pytest.approx(0.7) and r["release"] == "OPEN"
        for r in run()
    )
    with pytest.raises(ValueError, match="component"):
        run(1)
    (tmp_path / "ESM_ULS_01_domain.npz").unlink()
    with pytest.raises(ValueError, match="capture"):
        run()


def test_review_requires_both_states_and_honours_stop(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        joint.review(tmp_path)
    stop = tmp_path / "STOP"
    stop.touch()
    with pytest.raises(RuntimeError, match="Stopped"):
        joint.review(tmp_path, stop=stop)


def test_replay_does_not_replace_an_open_job(tmp_path):
    (tmp_path / "site.json").write_text("{}")
    (tmp_path / "interaction/B90P90/M1_ULS").mkdir(parents=True)
    stop = tmp_path / "STOP"
    stop.touch()
    with pytest.raises(ValueError, match="Partial trial"):
        joint.launch(tmp_path, 1, stop)


def test_reject_unsealed_and_changed_tables(tmp_path, monkeypatch):
    case = SimpleNamespace(root=tmp_path / "M1")
    monkeypatch.setattr(report, "_matches", lambda c: True)
    monkeypatch.setattr(report, "reports_root", lambda p: tmp_path)
    source = tmp_path / "Evidence.json"
    source.write_text("{}")
    monkeypatch.setattr(report.p28_review, "page", lambda c: tmp_path / "index.html")
    assert report.page(case) is None
    folder = tmp_path / report.TOGETHER / "P28_joint_test"
    folder.mkdir(parents=True)
    for key in report.REQUIRED:
        (folder / key).parent.mkdir(parents=True, exist_ok=True)
        (folder / key).write_text("unverified")
    (folder / "Evidence.json").write_text(
        json.dumps(
            {
                "pins": report.PINS,
                "baseline": report.sha256_file(source),
                "files": {k: "wrong" for k in report.REQUIRED},
            }
        )
    )
    assert report.page(case) is None
