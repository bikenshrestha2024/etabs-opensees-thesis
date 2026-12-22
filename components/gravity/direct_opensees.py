"""Direct OpenSees gravity run on an already converted model: no ETABS file, EDB, table or API is read.

Use when the conversion has been done and only the OpenSees model folder exists (``OpenSees_Complete_Gravity_Model.py`` next to
``OpenSees_Complete_Model_Data_V118.json`` and ``..._Config_V118.json``). The ETABS comparison workflow lives elsewhere
(``gui_and_reports``, ``three_case_comparison``, ``comparison_bundle``, ``etabs_reaction_support_filter``) and is NOT imported here;
``tests/test_direct_opensees_gravity_20261212.py`` enforces that boundary.

Supports: ``PHYSICAL_32`` (primary, the 32 user-confirmed foundation tags; the model builder selects them itself when the GUI-mode
flag is absent), ``SOURCE_76`` and ``WALL_BASE_97`` (diagnostic). Loads: the unfactored 1.0D + 1.0L ledger (``GRAVITY_1.0D_1.0L``)
or ``AS_CONFIGURED`` (seismic preload, a different purpose); NBC 105:2025 Table 5-1 seismic weight is a different case and is not built here.
Units: kN, m. Output: a new immutable case folder with the solver log, ``Gravity_Result_V110.json`` and
``Direct_OpenSees_Gravity_Summary.json``.

Result status is always ``DIRECT_OPENSEES_NUMERICAL_SOLVE_NOT_COMPARED_WITH_ETABS``. Equilibrium of the total reaction is not
per-joint ETABS equivalence and not engineering acceptance. [REF docs/source/components/gravity/direct_opensees.py.md]
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

SUPPORT_CASES = {"PHYSICAL_32": 32, "SOURCE_76": 76, "WALL_BASE_97": 97}
PROFILES = ("GRAVITY_1.0D_1.0L", "AS_CONFIGURED")
STATUS = "DIRECT_OPENSEES_NUMERICAL_SOLVE_NOT_COMPARED_WITH_ETABS"
_ETABS_ENV = ("OPENSEES_GRAVITY_ETABS_TABLE", "OPENSEES_GRAVITY_AUDIT_DIR", "OPENSEES_GRAVITY_GUI_MODE", "OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY")


def _read(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def prepare_direct_gravity(model_script, *, support_case: str = "PHYSICAL_32", profile: str = "GRAVITY_1.0D_1.0L") -> dict:
    """Validate the saved model and load/support profile for a direct gravity run.

    [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md §§A–B]
    """
    if support_case not in SUPPORT_CASES:
        raise ValueError(f"support_case must be one of {sorted(SUPPORT_CASES)}")
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {PROFILES}")
    model = Path(model_script).expanduser().resolve()
    if not model.is_file():
        raise FileNotFoundError(f"Select the generated OpenSees model script: {model}")
    folder = model.parent
    data_path = folder / "OpenSees_Complete_Model_Data_V118.json"
    cfg_path = folder / "OpenSees_Complete_Model_Config_V118.json"
    if not data_path.is_file() or not cfg_path.is_file():
        raise FileNotFoundError("The converted model folder needs OpenSees_Complete_Model_Data_V118.json and ..._Config_V118.json")
    report = folder / "OpenSees_Complete_Export_Report_V118.json"
    if report.is_file():
        errors = _read(report).get("assembly_errors", [])
        if errors:
            raise ValueError("Model assembly blocked: " + "; ".join(map(str, errors)))
    data, cfg = _read(data_path), _read(cfg_path)
    meta_path = folder / "OpenSees_Source_Model_Metadata_V118.json"
    meta = _read(meta_path) if meta_path.is_file() else {}
    if profile == "GRAVITY_1.0D_1.0L" and not data.get("unfactored_patterns"):
        raise ValueError("No unfactored pattern ledger in the model data; the converted model cannot give full 1.0D + 1.0L gravity.")
    from components.model.assembly import apply_gravity_profile
    context = apply_gravity_profile(data, cfg, profile, meta.get("pattern_types", {}))
    total = float(data["total_downward_load_kN"])
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    if support_case == "PHYSICAL_32":
        missing = [t for t in PROJECT_PRIMARY_32 if str(t) not in data["supports"]]
        if missing:
            raise ValueError(f"Model data lack physical support tags {missing}; this is not the thesis building export.")
        supports = sorted(PROJECT_PRIMARY_32)
    else:
        supports = sorted(int(t) for t, flags in data["supports"].items() if flags[2])
    from components.model.input_identity import input_identity
    return dict(model=model, supports=supports, total_kN=total, support_case=support_case, profile=profile, context=context,
                input_identity=input_identity(data))


def run_direct_gravity(model_script, *, python_exe=None, support_case: str = "PHYSICAL_32", profile: str = "GRAVITY_1.0D_1.0L",
                       steps: int = 10, output_root=None, expect_outrigger_storey=None, timeout_s=None) -> dict:
    """Run direct OpenSees gravity and save the summary for the selected profile.

    [REF docs/source/components/gravity/direct_opensees.py.md]
    """
    plan = prepare_direct_gravity(model_script, support_case=support_case, profile=profile)
    if expect_outrigger_storey is not None:
        from components.model.input_identity import verify_expected_outrigger_storeys
        verify_expected_outrigger_storeys(plan["input_identity"], expect_outrigger_storey)
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise ValueError("steps must be a positive integer")
    from components.gravity.runner_source import runner_source
    model = plan["model"]
    if output_root is None:
        from components.gravity.output_ownership import model_workspace
        output_root = model_workspace(model)
    token = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    # Absolute: the runner is started with cwd=case, so a relative root would resolve twice.
    case = Path(output_root).resolve() / "SOLVER_DIRECT_OPENSEES" / support_case / profile / token
    case.mkdir(parents=True, exist_ok=False)
    result_path, runner, log = case / "Gravity_Result_V110.json", case / "Gravity_Run_V110.py", case / "Gravity_Run_V110.log"
    runner.write_text(runner_source(model, result_path, plan["supports"], plan["total_kN"], steps, profile), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in _ETABS_ENV}
    env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", OPENSEES_SUPPORT_CASE=support_case)
    proc = subprocess.run([str(python_exe or sys.executable), str(runner)], cwd=str(case), capture_output=True, text=True,
                          errors="replace", env=env, encoding="utf-8", timeout=timeout_s)
    log.write_text(proc.stdout + ("\n--- STDERR ---\n" + proc.stderr if proc.stderr else ""), encoding="utf-8")
    payload = _read(result_path) if result_path.is_file() else {"ok": False, "error": f"Runner exited {proc.returncode} without a result."}
    ok = bool(payload.get("ok")) and proc.returncode == 0
    reactions = payload.get("reactions", []) if ok else []
    rz = sum(float(r.get("rz_kN", 0.0)) for r in reactions)
    summary = dict(status=STATUS, ok=ok, etabs_inputs_used="NONE", support_case=support_case, profile=profile,
                   input_identity=plan["input_identity"], model_script=str(model), applied_downward_load_kN=plan["total_kN"],
                   support_count=len(reactions) if ok else len(plan["supports"]), total_vertical_reaction_kN=rz if ok else None,
                   global_vertical_residual_kN=(rz - plan["total_kN"]) if ok else None,
                   error=None if ok else payload.get("error"), case_folder=str(case), result_json=str(result_path), log=str(log),
                   engineering_acceptance="NOT_VERIFIED",
                   note="Total-reaction balance is not per-joint ETABS equivalence; no ETABS data were read.")
    (case / "Direct_OpenSees_Gravity_Summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    return summary


def main(argv=None) -> dict:
    """Dispatch the gravity CLI. [REF docs/source/components/gravity/direct_opensees.py.md]"""
    import argparse
    p = argparse.ArgumentParser(description="Direct OpenSees gravity run on a converted model (no ETABS file needed).")
    p.add_argument("--model-script", required=True, help="OpenSees_Complete_Gravity_Model.py of the converted model folder")
    p.add_argument("--support-case", choices=sorted(SUPPORT_CASES), default="PHYSICAL_32")
    p.add_argument("--profile", choices=PROFILES, default="GRAVITY_1.0D_1.0L")
    p.add_argument("--steps", type=int, default=10)
    p.add_argument("--output-root", default=None)
    p.add_argument("--expect-outrigger-storey", nargs="+", type=int, default=None)
    o = p.parse_args(argv)
    out = run_direct_gravity(o.model_script, support_case=o.support_case, profile=o.profile, steps=o.steps,
                             output_root=o.output_root, expect_outrigger_storey=o.expect_outrigger_storey)
    print(json.dumps({k: out[k] for k in ("status", "ok", "input_identity", "applied_downward_load_kN", "total_vertical_reaction_kN",
                                         "global_vertical_residual_kN", "case_folder", "error")}, indent=2))
    return out


if __name__ == "__main__":
    raise SystemExit(0 if main()["ok"] else 1)
