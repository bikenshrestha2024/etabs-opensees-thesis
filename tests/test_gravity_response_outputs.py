"""Gravity runner writes frame member actions and shell resultants and links them for Studio."""
import ast
import json
from pathlib import Path

from components.gravity.runner_source import gravity_result_files, runner_source


def test_runner_writes_member_and_shell_actions_from_repository_modules(tmp_path):
    src = runner_source(tmp_path / "OpenSees_Complete_Gravity_Model.py", tmp_path / "Gravity_Result_V110.json",
                        [1, 2], 100.0, 5)
    ast.parse(src)
    root = Path(__file__).resolve().parents[1]
    assert f"REPO_ROOT = {str(root)!r}" in src
    assert (root / "components" / "shared" / "member_actions.py").is_file()
    assert (root / "components" / "shared" / "shell_actions.py").is_file()
    assert "_load('member_actions')" in src and "_load('shell_actions')" in src
    assert "'response_files':RESPONSE_FILES" in src
    # Output failure is recorded, never hidden and never fails the gravity solve.
    assert "RESPONSE_ERRORS.append('member_actions: '" in src


def test_gravity_result_files_adds_listed_response_files(tmp_path):
    result = tmp_path / "Gravity_Result_V110.json"
    (tmp_path / "A_Member_Actions.csv").write_text("x", encoding="utf-8")
    result.write_text(json.dumps({"ok": True, "response_files": ["A_Member_Actions.csv", "Missing.csv"]}),
                      encoding="utf-8")
    log = tmp_path / "run.log"
    files = gravity_result_files((result, log))
    assert files == (result, log, tmp_path / "A_Member_Actions.csv")
