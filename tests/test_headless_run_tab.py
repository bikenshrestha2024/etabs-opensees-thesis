"""Exploratory run tab helpers: no Tk, no solver.

[REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
"""
import json
import sys
from pathlib import Path

import pytest

from components.nonlinear_time_history import headless_run_tab as tab


def _cfg(tmp_path):
    cfg = json.loads(tab.TEMPLATE.read_text(encoding="utf-8"))
    model = tmp_path / "model"; model.mkdir()
    cfg.update(model_folder=str(model), output_dir=str(tmp_path / "out"))
    return cfg


def test_template_with_placeholders_is_not_launchable():
    problems = tab.config_problems(json.loads(tab.TEMPLATE.read_text(encoding="utf-8")))
    assert "model_folder is not set" in problems and "output_dir is not set" in problems


def test_configured_template_is_launchable(tmp_path):
    assert tab.config_problems(_cfg(tmp_path)) == []


def test_output_must_differ_from_model(tmp_path):
    cfg = _cfg(tmp_path); cfg["output_dir"] = cfg["model_folder"]
    assert any("must differ" in p for p in tab.config_problems(cfg))


def test_trial_and_first_full_configs(tmp_path):
    cfg = _cfg(tmp_path)
    assert tab.trial_config(cfg)["duration_s"] == 0.05
    full = tab.first_full_run_config({**cfg, "duration_s": 5})
    assert "duration_s" not in full and full["dt_s"] == 0.01 and "duration_s" in {**cfg, "duration_s": 5}


def test_commands_never_pass_approval_or_gate_flags():
    run = tab.build_command("run", config_path="c.json", output_root="o", seconds_per_step=15, allow_long=True, python="py")
    assert run == ["py", str(tab.RUNNER), "run", "c.json", "--output-root", "o", "--seconds-per-step", "15", "--allow-long"]
    plan = tab.build_command("plan", config_path="c.json", seconds_per_step=15, gravity_seconds=300, python="py")
    assert "--gravity-seconds" in plan and "--allow-long" not in plan
    assert tab.build_command("preflight", model_folder="m", python="py")[-1] == "m"
    for argv in (run, plan):
        assert not any("approv" in a for a in argv)


def test_bad_action_and_missing_args():
    with pytest.raises(ValueError):
        tab.build_command("approve")
    with pytest.raises(ValueError):
        tab.build_command("run")


def test_shipped_template_is_never_overwritten():
    with pytest.raises(ValueError):
        tab.write_config({}, tab.TEMPLATE)


def test_label_states_exploratory_and_unverified():
    assert "EXPLORATORY" in tab.EXPLORATORY_LABEL and "NOT_VERIFIED" in tab.EXPLORATORY_LABEL
