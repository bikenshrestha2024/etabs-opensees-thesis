"""Regression checks for the two wall-area paths and explicit coupling face cuts."""

from types import SimpleNamespace

import numpy as np
import pytest

from components.model.run_all_checks import study_wall_areas
from components.nbc105 import linear_foundation_combinations as linear
from components.nbc105.r90_beam_review import pier_shear
from components.nbc105.wall_section_actions import beam_faces


def test_default_site_prefers_both_reviewed_axes(tmp_path, monkeypatch):
    import json

    config = tmp_path / "config.json"
    aw = {"X": 2.0731745152354573, "Y": 2.2030803324099724}
    config.write_text(json.dumps({"core_trial": {"aw_m2": aw}}))
    case = SimpleNamespace(
        root=tmp_path, config_path=config, source_edb_sha256="edb", model_sha256="model"
    )
    candidate = {
        "source_edb_sha256": "edb",
        "assembled_model_sha256": "model",
        "seismic_height_m": 95,
        "aw_candidate_m2": {"X": 1.9306371191135734, "Y": aw["Y"]},
        "aw_evidence": {},
        "source_parameters": {},
    }
    monkeypatch.setattr(linear, "_source_snapshot", lambda *_: candidate)
    site = {"soil": "C", "Z": 0.35, "I": 1.0, "rmu": 3.5, "omegau": 1.4, "omegas": 1.2}
    assert linear._site_inputs(case, "ULS", site)[1]["aw_candidate_m2"] == aw
    assert (
        linear._site_inputs(case, "SLS", dict(site, aw_y_m2=aw["Y"]))[1][
            "aw_candidate_m2"
        ]
        == aw
    )
    with pytest.raises(ValueError, match="Aw X"):
        linear._site_inputs(case, "SLS", dict(site, aw_x_m2=1.931))
    config.write_text("{}")
    assert (
        linear._site_inputs(case, "ULS", site)[1]["aw_candidate_m2"]
        == candidate["aw_candidate_m2"]
    )
    with pytest.raises(ValueError):
        study_wall_areas({"core_trial": {"aw_m2": {"X": 2}}})


@pytest.mark.parametrize(
    "axis,expected", [(0, [-1, 3, 2, 4, 5, 6]), (1, [-2, 3, 1, 5, -4, 6])]
)
def test_opposite_global_end_signs(axis, expected):
    forces = np.arange(1, 7)
    ops = SimpleNamespace(eleForce=lambda tag: np.r_[forces, -forces])
    assert np.array_equal(beam_faces(ops, axis, [(1, 0), (2, 1)]), expected * 2)
    with pytest.raises(ValueError):
        beam_faces(
            SimpleNamespace(eleForce=lambda tag: [np.nan] * 12), axis, [(1, 0), (2, 1)]
        )


def test_two_rows_both_faces_and_section_cap():
    actions = SimpleNamespace(
        names=["ULS_GRAVITY", "ESM_ULS_X", "MRSM_ULS_Y", "MRSM_SLS_Y"],
        walls=[{"kind": "PIER", "member": "p", "z_low_m": z} for z in [0, 2.3]],
        wall_g=np.zeros((4, 2, 2, 6)),
        wall_e=np.zeros((4, 2, 2, 6)),
    )
    actions.wall_e[1, 1, 1, 1] = -5000
    actions.wall_e[2, 0, 0, 1] = 3500
    actions.wall_e[3, 0, 0, 1] = 9999
    m = {
        "steel_fy_MPa": 500,
        "walls": [
            {
                "pier": "p",
                "length_mm": 2000,
                "thickness_mm": 600,
                "fck_MPa": 45,
                "horizontal_bars": [16, 200],
                "vertical_steel_mm2": 20000,
            }
        ],
    }
    rows = list(pier_shear("M0", actions, m))
    assert [r["result"] for r in rows] == ["CHECKED", "SECTION REVIEW", "STEEL REVIEW"]
    assert rows[1]["cut"] == "TOP" and rows[1]["z_low_m"] == 2.3
    assert rows[2]["V_kN"] == 3500
