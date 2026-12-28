"""Tests for setup identity, duplicate dampers and restraint compatibility.
[REF docs/validation/FLOOR_TRANSFER.md]
"""

import json

import pytest

from components.nbc105 import slab550_setup as qa


def test_duplicate_legs_and_eccentric_apex():
    nodes = {"1": [0, 0, 0], "2": [6, 0, 0], "3": [3, 0, 3.8]}

    def leg(n):
        return {
            "source_frame": str(n),
            "node_i": n,
            "node_j": 3,
            "storey": 1,
            "parameters": {"Cd": 5200, "K": 362478.46104403114, "alpha": 0.4},
        }

    legs = [leg(1), leg(2)]
    assert qa._apexes("M2", nodes, legs, {"1", "2"}) == 1
    with pytest.raises(ValueError, match="host IDs"):
        qa._apexes("M2", nodes, legs, {"1"})
    legs[1]["node_i"] = 1
    with pytest.raises(ValueError, match="duplicate FVD"):
        qa._apexes("M2", nodes, legs, {"1", "2"})
    legs[1] = leg(2)
    nodes["2"] = [3.0, 3.0, 0.0]
    with pytest.raises(ValueError, match="apex"):
        qa._apexes("M2", nodes, legs, {"1", "2"})


def test_source_changes_invalidate_held_design(tmp_path):
    folder = tmp_path / qa.STUDY / "M1"
    assert "pending" in qa.review_note(folder, "sha")
    (folder / qa.ASSEMBLY).parent.mkdir(parents=True)
    for f in (qa.CONFIG, qa.ASSEMBLY):
        (folder / f).write_text("original")
    record = {
        "model_sha256": "sha",
        "config_sha256": qa._hash(folder / qa.CONFIG),
        "assembly_sha256": qa._hash(folder / qa.ASSEMBLY),
    }
    (tmp_path / qa.REPORT).mkdir()
    (tmp_path / qa.REPORT / "Setup.json").write_text(
        json.dumps({"state": "HOLD", "note": "hold", "layouts": {"M1": record}})
    )
    assert qa.review_note(folder, "sha") == "hold"
    (folder / qa.ASSEMBLY).write_text("corrected")
    assert "Updated" in qa.review_note(folder, "sha")
    assert qa.review_note(tmp_path / "Other" / "M1", "sha") is None


@pytest.mark.parametrize("t", [0.0, 0.028, 0.036])
def test_rc_inertia_about_wall_middle(t):
    section = qa.wall_target(0.6, t, 33541020.0, 0.5)
    E = section["linear_concrete_E_eq_kPa"]
    h = section["linear_concrete_h_eq_m"]
    assert E * h == pytest.approx(0.5 * 33541020.0 * (0.6 - t))
    # Assemble the two concrete leaves with the parallel-axis theorem.
    d = (0.6 - t) / 2
    i = 2 * (d**3 / 12 + d * ((0.6 + t) / 4) ** 2)
    assert E * h**3 / 12 == pytest.approx(0.5 * 33541020.0 * i)
    with pytest.raises(ValueError):
        qa.wall_target(0.6, 0.6, 33541020.0, 1.0)


def test_gross_rebar_or_arbitrary_net_value_is_not_accepted():
    shared = {"V": 0.6605000728614142 * 600 / 564, "N": 0.7548572261273306 * 600 / 564}
    rows = [
        {
            "pier": str(n),
            "plate_mm": 36,
            "thickness_mm": 600,
            "net_mm": 564,
            "plate_share": shared,
            "fck_MPa": 45,
        }
        for n in range(225)
    ]
    qa.check_schedule(rows)
    rows[1]["net_mm"] = 572
    with pytest.raises(ValueError, match="564 mm"):
        qa.check_schedule(rows)
    rows[1]["net_mm"] = 564
    rows[1]["plate_share"] = {"V": 0.6605000728614142, "N": 0.7548572261273306}
    with pytest.raises(ValueError, match="ratios"):
        qa.check_schedule(rows)


def test_joint_review_binds_all_models_and_rejects_stale_design(tmp_path, monkeypatch):
    """A changed layout invalidates the shared schedule. [REF docs/source/components/nbc105/slab550_setup.py.md]"""
    import hashlib
    study = tmp_path / qa.STUDY
    report = tmp_path / "review"
    report.mkdir()
    monkeypatch.setattr(qa, "_TRIAL", report)
    sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
    manifest = {}
    for layout in qa.PLAN:
        root = study / layout
        bars = root / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_235303"
        bars.mkdir(parents=True)
        (root / qa.MODEL).write_text(layout)
        (root / qa.CONFIG).write_text("config")
        (bars / "Reinforcement_Design.json").write_text("bars")
        manifest[layout] = [sha(layout), sha("config"), sha("bars")]
    (report / "index.html").write_text("review")
    (report / "source.json").write_text(json.dumps(dict(models=manifest, schedule=bars.name, html=sha("review"))))
    assert qa.trial_review(study) == report / "index.html"
    with pytest.raises(ValueError, match="loaded"):
        qa.trial_review(study, "M2", sha("M0"))
    newer = bars.with_name("20261227_123456")
    newer.mkdir()
    (newer / "Reinforcement_Design.json").write_text("other")
    with pytest.raises(ValueError, match="M6"):
        qa.trial_review(study)
    (report / "index.html").write_text("broken")
    with pytest.raises(ValueError, match="report"):
        qa.trial_review(study)


def test_current_pair_first_and_legacy_context(tmp_path):
    """Keep explicit historical runs reproducible. [REF docs/source/components/nbc105/slab550_setup.py.md]"""
    assert qa.preferred_event(tmp_path / qa.STUDY) == "Northridge"
    assert qa.preferred_event(tmp_path / "Archive") == "Kobe"
