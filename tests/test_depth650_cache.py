"""Synthetic files exercise the queue memory hint without invoking OpenSees."""
import json
from types import SimpleNamespace

import pytest

from components.model import lintel_beam_hinge as hinge
from components.nonlinear_time_history import depth650_cache as cache


@pytest.fixture
def saved(tmp_path, monkeypatch):
    config = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    config.write_text(json.dumps(dict(member_scope=dict(study="Depth650_4000", layout="M0"),
                                      outrigger_layout=dict(variant="M0", damped=False))))
    (tmp_path / hinge.DATA_FILENAME).write_text("{}")
    identity = hinge.model_identity(tmp_path)
    case = SimpleNamespace(root=tmp_path, config_path=config, can_launch_analyses=True, payload={},
                           model_sha256=identity["model_data_sha256"], config_sha256=identity["model_config_sha256"])
    monkeypatch.setattr(cache, "load_case", lambda root: case)
    monkeypatch.setattr(cache.retained_fvd, "selection", lambda case: None)
    monkeypatch.setattr(cache, "lintel_geometry", lambda payload, objects: {"depth_m": 1.5})
    objects = {str(i): dict(story=f"Story{i // 4 + 1}", bay=f"W{i % 4}") for i in range(100)}
    monkeypatch.setattr(cache, "lintel_objects", lambda: objects)
    data = dict(**identity, spectrum_config=dict(cache._SPECTRUM), basis=cache.HINGE_BASIS, nmodes=40,
                support_case="PHYSICAL_32", seismic_mass_policy="SOURCE_DISTRIBUTED",
                gravity_patterns_removed=True, modal_mass_gate="PASS_90_PERCENT",
                effective_modal_mass_ratio=dict(X=.95, Y=.97), jamb_connection=hinge.JAMB_CONNECTION,
                geometry={"depth_m": 1.5}, lintels=[dict(object=k, vu_kN=150.0, **v) for k, v in objects.items()])
    folder = cache.runs_folder(tmp_path) / "Coupling_Beam_Demand"
    folder.mkdir(parents=True)
    path = folder / f"ULS_{cache.HINGE_BASIS}_{case.model_sha256[:12]}_{case.config_sha256[:12]}.json"
    path.write_text(json.dumps(data))
    job = dict(root=tmp_path, name="M0", model_sha256=case.model_sha256,
               plan=dict(level="NONLINEAR_RC", reinforcement="DESIGNED", coupling_beams="HINGE", limit_state="ULS"))
    return job, path, data


def test_read_only_exact_hit_and_changed_input_files(saved):
    job, path, _ = saved
    original = path.read_bytes()
    assert cache.ready(job)
    assert path.read_bytes() == original
    (job["root"] / hinge.DATA_FILENAME).write_text('{"changed":true}')
    assert not cache.ready(job)


@pytest.mark.parametrize("key,value", [
    ("support_case", "ALL"), ("seismic_mass_policy", "OTHER"), ("gravity_patterns_removed", False),
    ("effective_modal_mass_ratio", {"X": .99, "Y": .89}), ("basis", "OTHER"),
    ("jamb_connection", "OLD"), ("geometry", {"depth_m": 1.4}), ("nmodes", 30),
    ("spectrum_config", dict(cache._SPECTRUM, Z=.4)), ("lintels", []),
])
def test_demand_from_another_assembly_or_analysis(saved, key, value):
    job, path, data = saved
    data[key] = value
    path.write_text(json.dumps(data))
    assert not cache.ready(job)


@pytest.mark.parametrize("key", ["model_data_sha256", "model_config_sha256"])
def test_matching_name_prefix_is_insufficient(saved, key):
    job, path, data = saved
    data[key] = data[key][:12] + "0" * 52
    path.write_text(json.dumps(data))
    assert not cache.ready(job)


@pytest.mark.parametrize("change", [dict(level="ELASTIC_TOWER"), dict(limit_state="SLS"),
                                    dict(site={"Z": .4}), dict(reinforcement="TEMPLATE")])
def test_excludes_ineligible_plans(saved, change):
    job, _, _ = saved
    job["plan"].update(change)
    assert not cache.ready(job)


def test_incomplete_demand_and_unreadable_file(saved):
    job, path, data = saved
    data["lintels"].pop()
    path.write_text(json.dumps(data))
    assert not cache.ready(job)
    path.write_text("{")
    assert not cache.ready(job)
    path.rename(path.with_name("unrelated.json"))
    assert not cache.ready(job)


def test_wrong_queue_layout_or_digest(saved):
    job, _, _ = saved
    assert not cache.ready(dict(job, name="M1"))
    assert not cache.ready(dict(job, model_sha256="0" * 64))
