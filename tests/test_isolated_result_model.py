"""Report generation for isolated NLTHA runs without a parent model."""
import hashlib
import json

import pytest

from components.nonlinear_time_history import report_tables as tables


def test_isolated_result_is_bound_to_its_exact_input(tmp_path):
    run = tmp_path / "case"
    model = run / "NONLINEAR_RC" / "isolated_model" / tables.MODEL
    model.parent.mkdir(parents=True)
    model.write_bytes(b'{"shells": [42]}')
    card = run / "Inputs.json"
    card.write_text(json.dumps({"model_sha256": hashlib.sha256(model.read_bytes()).hexdigest()}))
    assert tables.payload({"folder": run}) == {"shells": [42]}
    (tmp_path / tables.MODEL).write_text('{"shells": [7]}')
    assert tables.payload({"folder": run}) == {"shells": [42]}
    model.write_bytes(b'{"shells": [8]}')
    with pytest.raises(ValueError, match="Isolated model"):
        tables.payload({"folder": run})
    card.write_text("{}")
    with pytest.raises(ValueError, match="Isolated model"):
        tables.payload({"folder": run})


def test_original_ancestor_lookup(tmp_path):
    run = {"folder": tmp_path / "run"}
    assert tables.payload(run) is None
    (tmp_path / tables.MODEL).write_text('{"shells": [1]}')
    assert tables.payload(run) == {"shells": [1]}
