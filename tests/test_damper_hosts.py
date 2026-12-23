"""A damped layout must not keep its replaced steel braces in an elastic model."""
import json

import pytest

from components.model import damper_hosts as hosts

DATA = dict(frames=[dict(object="7", category="BRACE"), dict(object="8", category="BRACE"),
                    dict(object="9", category="BEAM")])
SHA = dict(model_sha256="m", config_sha256="c")


def _review(folder, frames, **identity):
    path = hosts.review_path(folder, "m")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dict(identity={**SHA, **identity}, proposed=[dict(source_frame=f) for f in frames])))


def _resolve(folder, selection=hosts.AUTO, damped=True, data=DATA):
    return hosts.resolve(folder, data, dict(outrigger_layout=dict(damped=damped)), selection, **SHA)


def test_replaced_braces_leave_and_others_stay(tmp_path):
    _review(tmp_path, ["8", "7", "7"])
    assert _resolve(tmp_path) == dict(status="OMITTED", frames=["7", "8"])
    assert _resolve(tmp_path, hosts.KEEP)["frames"] == []
    assert _resolve(tmp_path, damped=False) == dict(status="NOT_A_DAMPED_LAYOUT", frames=[])


def test_missing_or_foreign_review_is_reported_not_guessed(tmp_path, capsys):
    assert _resolve(tmp_path)["status"] == "KEPT_NO_SIZING_REVIEW"
    assert "too stiff" in capsys.readouterr().out
    _review(tmp_path, ["7"], config_sha256="older")
    assert _resolve(tmp_path)["status"] == "KEPT_REVIEW_IS_FOR_ANOTHER_MODEL"


def test_linear_history_stops_without_a_current_review(tmp_path):
    with pytest.raises(ValueError, match="KEPT_NO_SIZING_REVIEW"):
        hosts.require_hosts(tmp_path, layout=dict(damped=True), **SHA)
    assert hosts.require_hosts(tmp_path, layout=dict(damped=False), **SHA)["frames"] == []
    _review(tmp_path, ["7"])
    assert hosts.require_hosts(tmp_path, layout=dict(damped=True), **SHA)["frames"] == ["7"]


def test_a_beam_can_not_be_a_damper_host(tmp_path):
    with pytest.raises(ValueError, match="steel braces"):
        _resolve(tmp_path, ["9"])


def test_staged_copies_receive_the_list(tmp_path):
    assert _resolve(tmp_path, ["8"]) == dict(status="OMITTED", frames=["8"])
